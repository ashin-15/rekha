import { ID_PATTERN, requiresSourceKey } from "../contract";
import type { Ingestion, IngestionFormat, Job } from "../contract";
import { errorMessage, WorkspaceError, workspaceRequest } from "./api";

const MAX_ACTIVE_JOBS = 4;
const MAX_STATUS_REQUESTS = 2;
const MAX_UPLOAD_RETRIES = 3;
const POLL_INTERVAL_MS = 2_000;
const MAX_BACKOFF_MS = 30_000;
const REQUEST_TIMEOUT_MS = 35_000;

export type Upload = { file: File; format: IngestionFormat; key: string };

export type ImportStatus =
  | { phase: "waiting" | "uploading" | "upload_retry" }
  | { phase: "tracking" | "status_retry"; ingestion: Ingestion; job?: Job }
  | { phase: "finished"; ingestion: Ingestion; job: Job }
  | { phase: "error"; error: string; ingestion?: Ingestion };

type ActiveJob = {
  ingestion: Ingestion;
  job?: Job;
  due: number;
  failures: number;
};

function retryDelay(failures: number) {
  const upper = Math.min(2 ** Math.min(failures, 5) * 1_000, MAX_BACKOFF_MS);
  return upper * (0.5 + Math.random() * 0.5);
}

function retryAfterDelay(error: unknown) {
  const value = error instanceof WorkspaceError ? error.retryAfter?.trim() : undefined;
  if (!value) return 0;
  const delay = /^\d+$/.test(value) ? Number(value) * 1_000 : Date.parse(value) - Date.now();
  return Number.isFinite(delay) ? Math.max(0, delay) : 0;
}

function ambiguous(error: unknown) {
  return !(error instanceof WorkspaceError) || error.status === 408 || error.status >= 500;
}

export function runImportBatch(
  uploads: readonly (Upload | undefined)[],
  credential: string | undefined,
  ownerSignal: AbortSignal,
  update: (index: number, status: ImportStatus) => void,
  onFinish: () => void,
  onIndexed?: () => void,
) {
  const controller = new AbortController();
  const signal = controller.signal;
  const active = new Map<number, ActiveJob>();
  let next = 0;
  let uploading = false;
  let polls = 0;
  let uploadDue = 0;
  let throttledUntil = 0;
  let uploadRetries = 0;
  let uploadFailures = 0;
  let indexed = false;
  let indexedSinceRefresh = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  function cancel() {
    clearTimeout(timer);
    controller.abort();
    ownerSignal.removeEventListener("abort", cancel);
  }

  function finish() {
    cancel();
    if (indexedSinceRefresh) onIndexed?.();
    onFinish();
  }

  function stopForSession(error: WorkspaceError, index: number) {
    update(index, { phase: "error", error: error.message, ingestion: active.get(index)?.ingestion });
    for (const [position, entry] of active) {
      if (position !== index) {
        update(position, { phase: "error", error: error.message, ingestion: entry.ingestion });
      }
    }
    if (uploading && next !== index) {
      update(next, { phase: "error", error: "Upload acceptance unknown. Check the source inventory after signing in." });
    }
    for (let position = next + Number(uploading); position < uploads.length; position += 1) {
      if (uploads[position]) update(position, { phase: "error", error: "File was not sent. Sign in to import it." });
    }
    finish();
  }

  function requestSignal() {
    return AbortSignal.any([signal, AbortSignal.timeout(REQUEST_TIMEOUT_MS)]);
  }

  function applyThrottle(error: unknown, delay: number) {
    const retryAfter = retryAfterDelay(error);
    if (retryAfter || (error instanceof WorkspaceError && error.status === 429)) {
      throttledUntil = Math.max(throttledUntil, Date.now() + Math.max(delay, retryAfter));
    }
  }

  async function send(index: number, upload: Upload) {
    uploading = true;
    update(index, { phase: "uploading" });
    const data = new FormData();
    data.append("format", upload.format);
    data.append("file", upload.file);
    if (requiresSourceKey(upload.format)) data.append("source_key", upload.key);
    try {
      const ingestion = await workspaceRequest<Ingestion>("ingestions", credential, requestSignal(), data);
      if (signal.aborted) return;
      if (typeof ingestion.job_id !== "string" || !ID_PATTERN.test(ingestion.job_id)
        || !Array.isArray(ingestion.rejected_sources)) throw new WorkspaceError(503);
      active.set(index, { ingestion, due: Date.now(), failures: 0 });
      update(index, { phase: "tracking", ingestion });
      uploadFailures = 0;
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof WorkspaceError && error.status === 401) {
        stopForSession(error, index);
        return;
      }
      if (error instanceof WorkspaceError && error.status === 429) {
        const delay = retryDelay(uploadRetries + 1);
        applyThrottle(error, delay);
        if (uploadRetries < MAX_UPLOAD_RETRIES) {
          uploadRetries += 1;
          uploading = false;
          update(index, { phase: "upload_retry" });
          pump();
          return;
        }
      }
      const unknown = ambiguous(error);
      if (unknown) {
        const delay = retryDelay(++uploadFailures);
        uploadDue = Date.now() + delay;
        applyThrottle(error, delay);
      } else {
        uploadFailures = 0;
      }
      update(index, {
        phase: "error",
        error: unknown ? "Upload acceptance unknown. Check the source inventory before importing this file again." : errorMessage(error),
      });
    }
    uploading = false;
    uploadRetries = 0;
    next = index + 1;
    pump();
  }

  async function poll(index: number, entry: ActiveJob) {
    polls += 1;
    entry.due = Infinity;
    try {
      const job = await workspaceRequest<Job>(`jobs/${encodeURIComponent(entry.ingestion.job_id)}`, credential, requestSignal());
      if (signal.aborted) return;
      const pending = job.status === "queued" || job.status === "running";
      const finished = job.status === "succeeded" || job.status === "partial_failure" || job.status === "failed";
      if (job.id !== entry.ingestion.job_id || job.kind !== "ingestion" || !job.counts
        || (!pending && !finished) || !Array.isArray(job.errors)) throw new WorkspaceError(503);
      entry.job = job;
      entry.failures = 0;
      if (pending) {
        entry.due = Date.now() + POLL_INTERVAL_MS + Math.random() * 250;
        update(index, { phase: "tracking", ingestion: entry.ingestion, job });
      } else {
        active.delete(index);
        update(index, { phase: "finished", ingestion: entry.ingestion, job });
        if (job.counts.succeeded > 0) {
          indexedSinceRefresh = indexed;
          if (!indexed) onIndexed?.();
          indexed = true;
        }
      }
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof WorkspaceError && error.status === 401) {
        stopForSession(error, index);
        return;
      }
      if (ambiguous(error) || (error instanceof WorkspaceError && error.status === 429)) {
        const delay = retryDelay(++entry.failures);
        applyThrottle(error, delay);
        entry.due = Date.now() + delay;
        update(index, { phase: "status_retry", ingestion: entry.ingestion, job: entry.job });
      } else {
        active.delete(index);
        update(index, { phase: "error", error: `Status unavailable. ${errorMessage(error)}`, ingestion: entry.ingestion });
      }
    }
    polls -= 1;
    pump();
  }

  function pump() {
    clearTimeout(timer);
    if (signal.aborted) return;
    while (next < uploads.length && !uploads[next]) next += 1;
    if (next === uploads.length && active.size === 0) {
      finish();
      return;
    }

    const now = Date.now();
    let wake = Infinity;
    for (const [index, entry] of active) {
      if (polls === MAX_STATUS_REQUESTS) break;
      const due = Math.max(entry.due, throttledUntil);
      if (due <= now) void poll(index, entry);
      else wake = Math.min(wake, due);
    }

    const upload = uploads[next];
    if (!uploading && upload && active.size < MAX_ACTIVE_JOBS) {
      const due = Math.max(uploadDue, throttledUntil);
      if (due <= now) void send(next, upload);
      else wake = Math.min(wake, due);
    }
    if (Number.isFinite(wake)) {
      timer = setTimeout(pump, Math.max(0, Math.min(wake - Date.now(), 2_147_483_647)));
    }
  }

  if (ownerSignal.aborted) return;
  ownerSignal.addEventListener("abort", cancel, { once: true });
  pump();
}
