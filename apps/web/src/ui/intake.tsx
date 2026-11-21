"use client";

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { ID_PATTERN, MAX_UPLOAD_BYTES, uploadFormat } from "../contract";
import type { Ingestion, Job, SourceFailure } from "../contract";
import { WorkbenchIcon } from "./workbench-icon";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";

const jobLabels: Record<Job["status"], string> = {
  queued: "Queued",
  running: "Indexing sources",
  succeeded: "Import complete",
  partial_failure: "Import finished with rejections",
  failed: "Import failed",
};

const deletionLabels: Record<Job["status"], string> = {
  queued: "Cleanup queued",
  running: "Cleaning up source",
  succeeded: "Cleanup complete",
  partial_failure: "Cleanup incomplete",
  failed: "Cleanup failed",
};

const sourceFailures: Record<SourceFailure["code"], string> = {
  invalid_source: "Invalid source",
  duplicate_source_key: "Duplicate source key",
  unsupported_source: "Unsupported source",
  indexing_failed: "Indexing failed",
};

function SourceErrors({ errors }: { errors: SourceFailure[] }) {
  if (!errors.length) return null;
  return (
    <ul className="source-errors">
      {errors.map((error, index) => (
        <li key={`${error.input_index}-${error.code}-${index}`}>
          Source {error.input_index + 1}: {sourceFailures[error.code] ?? "Source rejected"}
        </li>
      ))}
    </ul>
  );
}

export function JobStatus({ id, ingestion, credential, onIndexed }: {
  id: string;
  ingestion?: Ingestion;
  credential?: string;
  onIndexed?: () => void;
}) {
  const [job, setJob] = useState<Job>();
  const [failure, setFailure] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const cleanupStatus = useRef<HTMLDivElement>(null);
  const deletion = !ingestion;
  const labels = deletion ? deletionLabels : jobLabels;

  useEffect(() => {
    if (deletion) cleanupStatus.current?.focus();
  }, [deletion]);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await workspaceRequest<Job>(`jobs/${encodeURIComponent(id)}`, credential, controller.signal);
        if (controller.signal.aborted) return;
        if (result.id !== id || result.kind !== (deletion ? "deletion" : "ingestion")) {
          throw new Error("Unexpected job response");
        }
        setJob(result);
        if (result.status === "queued" || result.status === "running") {
          timer = setTimeout(poll, 1_000);
        } else if (!deletion && result.counts.succeeded > 0) {
          onIndexed?.();
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setJob(undefined);
          setFailure(errorMessage(error));
        }
      }
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [id, credential, attempt, deletion, onIndexed]);

  const errors = new Map<string, SourceFailure>();
  for (const error of [...(ingestion?.rejected_sources ?? []), ...(deletion ? [] : job?.errors ?? [])]) {
    errors.set(`${error.input_index}:${error.code}`, error);
  }

  const ready = job ? job.counts.succeeded + job.counts.unchanged : 0;

  return (
    <section className="job" data-status={job?.status} aria-label={deletion ? "Source cleanup" : "Latest import"}>
      <div className="job-status" role="status" ref={cleanupStatus} tabIndex={deletion ? -1 : undefined}>
        <strong>{job?.status === "succeeded" && <WorkbenchIcon name="check" />}{job ? labels[job.status] : deletion ? "Source deleted. Cleanup status pending." : "Import submitted"}</strong>
        {job && !deletion && (
          <>
            <span>{ready} of {job.counts.total} sources ready</span>
            {job.counts.total > 0 && (
              <progress className="job-progress" value={ready} max={job.counts.total} aria-hidden="true" />
            )}
          </>
        )}
      </div>
      <SourceErrors errors={[...errors.values()]} />
      {failure && (
        <>
          <p className="error" role="alert">{failure}</p>
          <button type="button" className="secondary" onClick={() => { setFailure(undefined); setAttempt(attempt + 1); }}>
            Retry status
          </button>
        </>
      )}
    </section>
  );
}

export function Intake({ credential, onIndexed }: {
  credential?: string;
  onIndexed: () => void;
}) {
  const { start: startRequest } = useLatestRequest();
  const [file, setFile] = useState<File>();
  const [key, setKey] = useState("");
  const [pending, setPending] = useState(false);
  const [issue, setIssue] = useState<string>();
  const [last, setLast] = useState<{ result: Ingestion; attempt: number; filename: string }>();
  const format = file ? uploadFormat(file.name) : undefined;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (!file || !format) {
      setIssue("Choose a Markdown, plain text, or JSON export file.");
      return;
    }
    if (file.size === 0 || file.size > MAX_UPLOAD_BYTES) {
      setIssue(file.size ? "The file exceeds the 2 MiB limit." : "Choose a file with content.");
      return;
    }
    if (format !== "export_json" && !ID_PATTERN.test(key)) {
      setIssue("Use 1 to 128 letters, digits, hyphens, or underscores for the source key.");
      return;
    }
    const data = new FormData();
    data.append("format", format);
    data.append("file", file);
    if (format !== "export_json") data.append("source_key", key);
    setIssue(undefined);
    setPending(true);
    const signal = startRequest();
    try {
      const result = await workspaceRequest<Ingestion>("ingestions", credential, signal, data);
      if (!signal.aborted) {
        setLast((previous) => ({ result, filename: file.name, attempt: (previous?.attempt ?? 0) + 1 }));
      }
    } catch (error) {
      if (!signal.aborted) setIssue(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <aside className="intake" aria-labelledby="import-heading">
      <div className="intake-form">
        <h2 id="import-heading">Import a source</h2>
        <p className="muted">Add Markdown, plain text, or a version-1 JSON export. Up to 2 MiB.</p>
        <form onSubmit={submit}>
          <label htmlFor="source-file">Source file</label>
          <input id="source-file" type="file" accept=".md,.markdown,.txt,.json" disabled={pending}
            onChange={(event) => {
              const selected = event.target.files?.[0];
              setFile(selected);
              setKey(selected?.name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_-]+/g, "-").slice(0, 128) || "");
              setIssue(undefined);
            }}
          />
          {format && format !== "export_json" && (
            <div className="form-field">
              <label htmlFor="source-key">Source key</label>
              <input id="source-key" type="text" autoComplete="off" maxLength={128}
                value={key} onChange={(event) => setKey(event.target.value)} disabled={pending}
                aria-describedby="key-tip" />
              <p id="key-tip" className="hint">Reuse this key when replacing the same source.</p>
            </div>
          )}
          <button type="submit" className="secondary" disabled={pending}>
            {pending ? "Uploading…" : "Import source"}
          </button>
          <div role="status" className="sr-only">{pending ? "Uploading source" : ""}</div>
          {issue && <p className="error" role="alert">{issue}</p>}
        </form>
      </div>
      <div className="intake-jobs">
        <h2>Indexing status</h2>
        {last ? (
          <>
            <dl className="latest-source"><dt>Latest file</dt><dd>{last.filename}</dd></dl>
            <JobStatus key={last.attempt} id={last.result.job_id} ingestion={last.result}
              credential={credential} onIndexed={credential ? onIndexed : undefined} />
          </>
        ) : <p className="empty">Import a source to track its progress here.</p>}
      </div>
    </aside>
  );
}
