"use client";

import { Button } from "@/components/ui/button";

import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { DragEvent, FormEvent, ReactNode, Ref } from "react";
import { ID_PATTERN, MAX_UPLOAD_BYTES, requiresSourceKey, uploadFormat } from "../contract";
import type { Ingestion, IngestionFormat, Job, SourceFailure } from "../contract";
import { WorkbenchIcon } from "./workbench-icon";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import { runImportBatch } from "./import-batch";
import type { ImportStatus, Upload } from "./import-batch";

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

export function JobStatus({ id, credential, kind = "deletion" }: {
  id: string;
  credential?: string;
  kind?: Job["kind"];
}) {
  const [job, setJob] = useState<Job>();
  const [failure, setFailure] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const cleanupStatus = useRef<HTMLDivElement>(null);
  const deletion = kind === "deletion";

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
        if (result.id !== id || result.kind !== kind) {
          throw new Error("Unexpected job response");
        }
        setJob(result);
        if (result.status === "queued" || result.status === "running") {
          timer = setTimeout(poll, 1_000);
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
  }, [id, credential, attempt, kind]);

  return (
    <JobResult job={job} kind={kind} label={deletion ? "Source cleanup" : "Latest import"} statusRef={cleanupStatus}>
      {failure && (
        <>
          <p className="error" role="alert">{failure}</p>
          <Button type="button" variant="outline" size="lg" onClick={() => { setFailure(undefined); setAttempt(attempt + 1); }}>
            Retry status
          </Button>
        </>
      )}
    </JobResult>
  );
}

function JobResult({ job, ingestion, label, kind = "ingestion", statusRef, announce = true, children }: {
  job?: Job;
  ingestion?: Ingestion;
  label: string;
  kind?: Job["kind"];
  statusRef?: Ref<HTMLDivElement>;
  announce?: boolean;
  children?: ReactNode;
}) {
  const deletion = kind === "deletion";
  const labels = deletion ? deletionLabels : jobLabels;
  const errors = new Map<string, SourceFailure>();
  for (const error of [...(ingestion?.rejected_sources ?? []), ...(deletion ? [] : job?.errors ?? [])]) {
    errors.set(`${error.input_index}:${error.code}`, error);
  }

  const ready = job ? job.counts.succeeded + job.counts.unchanged : 0;

  return (
    <section className="job" data-status={job?.status} aria-label={label}>
      <div className="job-status" role="status" aria-live={announce ? undefined : "off"} ref={statusRef}
        tabIndex={deletion ? -1 : undefined}>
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
      {children}
    </section>
  );
}

type SelectedFile = { file: File; key: string; format?: IngestionFormat };
type Batch = {
  attempt: number;
  files: { filename: string; status: ImportStatus }[];
};

function prepareUpload({ file, key, format }: SelectedFile): Upload | { error: string } {
  if (!format) return { error: "Choose Markdown, plain text, a JSON export, or a Backstage YAML snapshot." };
  if (file.size === 0) return { error: "Choose a file with content." };
  if (file.size > MAX_UPLOAD_BYTES) return { error: "The file exceeds the 2 MiB limit." };
  if (requiresSourceKey(format) && !ID_PATTERN.test(key)) {
    return { error: "Use 1 to 128 letters, digits, hyphens, or underscores for the source key." };
  }
  return { file, format, key };
}

export type ReplacementTarget = { key: string; format: "markdown" | "text" };

export function Intake({ credential, onIndexed, onPendingChange, replacement, cancelReplacement, open, onClose }: {
  credential?: string;
  onIndexed?: () => void;
  onPendingChange: (pending: boolean) => void;
  replacement?: ReplacementTarget;
  cancelReplacement: () => void;
  open: boolean;
  onClose: () => void;
}) {
  const { start: startRequest } = useLatestRequest();
  const fileInput = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [selected, setSelected] = useState<SelectedFile[]>([]);
  const [draggingFile, setDraggingFile] = useState(false);
  const [pending, setPending] = useState(false);
  const [issue, setIssue] = useState<string>();
  const [batch, setBatch] = useState<Batch>();
  const multiple = selected.length > 1;
  const completed = batch?.files.filter(({ status }) => status.phase === "finished" || status.phase === "error").length ?? 0;
  const reconnecting = batch?.files.some(({ status }) => status.phase === "status_retry");
  const throttled = batch?.files.some(({ status }) => status.phase === "upload_retry");

  useEffect(() => {
    const target = dialog.current;
    if (!target) return;
    if (open && !target.open) {
      target.showModal();
      fileInput.current?.focus();
    }
    else if (!open && target.open) target.close();
  }, [open]);

  useEffect(() => {
    if (fileInput.current) fileInput.current.value = "";
    setSelected([]);
    setIssue(undefined);
  }, [replacement]);

  function selectFiles(files: FileList | null) {
    setSelected(Array.from(files ?? [], (file) => ({
      file,
      format: uploadFormat(file.name),
      key: replacement?.key ?? file.name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_-]+/g, "-").slice(0, 128),
    })));
    setIssue(undefined);
  }

  function dropFiles(event: DragEvent<HTMLDivElement>) {
    setDraggingFile(false);
    if (!event.dataTransfer.types.includes("Files")) return;
    event.preventDefault();
    const files = event.dataTransfer.files;
    if (pending || !fileInput.current || files.length === 0) return;
    fileInput.current.files = files;
    selectFiles(files);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    if (selected.length === 0) {
      setIssue("Choose Markdown, plain text, a JSON export, or a Backstage YAML snapshot.");
      return;
    }

    if (replacement && (selected.length !== 1 || selected[0].format !== replacement.format)) {
      setIssue(`Choose one ${replacement.format === "markdown" ? "Markdown" : "plain text"} replacement file.`);
      return;
    }

    const candidates = selected.map((entry) => prepareUpload(replacement ? { ...entry, key: replacement.key } : entry));
    if (candidates.length === 1 && "error" in candidates[0]) {
      setIssue(candidates[0].error);
      return;
    }
    const keyCounts = new Map<string, number>();
    for (const candidate of candidates) {
      if ("format" in candidate && requiresSourceKey(candidate.format)) {
        keyCounts.set(candidate.key, (keyCounts.get(candidate.key) ?? 0) + 1);
      }
    }
    const uploads = candidates.map((candidate) => {
      if ("format" in candidate && requiresSourceKey(candidate.format) && (keyCounts.get(candidate.key) ?? 0) > 1) {
        return { error: "Use a unique source key in this batch." };
      }
      return candidate;
    });
    setBatch((previous) => ({
      attempt: (previous?.attempt ?? 0) + 1,
      files: uploads.map((upload, index) => ({
        filename: selected[index].file.name,
        status: "error" in upload ? { phase: "error", error: upload.error } : { phase: "waiting" },
      })),
    }));
    setIssue(undefined);
    dialog.current?.close();
    if (!uploads.some((upload) => "format" in upload)) return;

    setPending(true);
    onPendingChange(true);
    runImportBatch(
      uploads.map((upload) => "format" in upload ? upload : undefined),
      credential,
      startRequest(),
      (index, status) => {
        setBatch((current) => current && ({
          ...current,
          files: current.files.map((file, position) => position === index ? { ...file, status } : file),
        }));
      },
      () => {
        setPending(false);
        onPendingChange(false);
      },
      onIndexed,
    );
  }

  return (
    <>
    <dialog className="source-import-dialog" ref={dialog} aria-labelledby="import-heading" onClose={onClose}>
      <div className="dialog-header">
        <h1 id="import-heading">{replacement ? "Replace source" : "Import a source"}</h1>
        <form method="dialog"><button type="submit" className="secondary dialog-close" aria-label="Close"><X size={18} aria-hidden="true" /></button></form>
      </div>
      <div className="intake-form" data-dragging-file={draggingFile && !pending ? true : undefined}
        onDragEnter={(event) => {
          if (!event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          if (!pending) setDraggingFile(true);
        }}
        onDragOver={(event) => {
          if (!event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = pending ? "none" : "copy";
        }}
        onDragLeave={(event) => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) {
            setDraggingFile(false);
          }
        }}
        onDrop={dropFiles}
      >
        {replacement && (
          <p>Replacing <strong>{replacement.key}</strong>.{" "}
            <button type="button" className="brief-link" disabled={pending} onClick={cancelReplacement}>Cancel replacement</button>
          </p>
        )}
        <p className="muted" id="source-file-hint">
          Choose or drop Markdown, plain text, version-1 JSON exports, or Backstage YAML snapshots. Up to 2 MiB per file.
        </p>
        <form aria-labelledby="import-heading" onSubmit={submit}>
          <label htmlFor="source-file">Source file</label>
          <input id="source-file" type="file" accept=".md,.markdown,.txt,.json,.yaml,.yml" multiple={!replacement} disabled={pending}
            ref={fileInput} aria-describedby="source-file-hint" autoFocus
            onChange={(event) => selectFiles(event.currentTarget.files)}
          />
          {selected.map(({ file, format, key }, index) => {
            const keyId = multiple ? `source-key-${index}` : "source-key";
            const needsKey = requiresSourceKey(format);
            if (!multiple && !needsKey) return null;
            return (
              <div className="form-field" key={index}>
                {multiple && <p className="intake-filename">{file.name}</p>}
                {needsKey && (
                  <>
                    <label htmlFor={keyId}>
                      Source key{multiple && <span className="sr-only"> for {file.name}</span>}
                    </label>
                    <input id={keyId} type="text" autoComplete="off" maxLength={128}
                      value={replacement?.key ?? key} disabled={pending || Boolean(replacement)} aria-describedby="key-tip"
                      onChange={(event) => {
                        const value = event.currentTarget.value;
                        setSelected((current) => current.map((entry, position) => (
                          position === index ? { ...entry, key: value } : entry
                        )));
                      }} />
                  </>
                )}
              </div>
            );
          })}
          {selected.some(({ format }) => requiresSourceKey(format)) && (
            <p id="key-tip" className="hint">Reuse a source key when replacing the same source.</p>
          )}
          {selected.some(({ format }) => format === "backstage_yaml") && (
            <p className="hint">A catalog snapshot replaces the previous snapshot for the catalog and environment named in its header.</p>
          )}
          <Button type="submit" variant="outline" size="lg" disabled={pending}>
            {pending ? "Import in progress" : multiple ? "Import sources" : "Import source"}
          </Button>
          <div role="status" className="sr-only">
            {pending ? null : multiple ? `${selected.length} files selected` : selected[0]?.file.name}
          </div>
          {issue && <p className="error" role="alert">{issue}</p>}
        </form>
      </div>
    </dialog>
      <section className="intake-jobs" aria-labelledby="indexing-heading">
        <h2 id="indexing-heading">Indexing status</h2>
        {batch && (batch.files.length > 1 || reconnecting || throttled) && (
          <div className="job-status">
            <div role="status">
              {batch.files.length > 1 && <div>{completed} of {batch.files.length} files finished</div>}
              {reconnecting && <div>Reconnecting to check import status. Already submitted files will be checked again automatically.</div>}
              {!reconnecting && throttled && <div>Uploads are temporarily limited. Import will resume automatically.</div>}
            </div>
            {batch.files.length > 1 && (
              <progress className="job-progress" aria-label="Files finished" value={completed} max={batch.files.length} />
            )}
          </div>
        )}
        {batch ? batch.files.map(({ filename, status }, index) => {
          const label = batch.files.length > 1 ? `Import ${filename}` : "Latest import";
          const announce = batch.files.length === 1;
          return (
            <div className="intake-result" key={`${batch.attempt}:${index}`}>
              <p className="intake-filename">{filename}</p>
              {status.phase === "finished" || status.phase === "tracking" || status.phase === "status_retry" ? (
                <JobResult ingestion={status.ingestion} job={status.job} label={label} announce={announce} />
              ) : (
                <section className="job" aria-label={label}>
                  {status.phase === "error" ? (
                    <>
                      <p className="error" role="alert">{status.error}</p>
                      <SourceErrors errors={status.ingestion?.rejected_sources ?? []} />
                    </>
                  ) : (
                    <div role="status" aria-live={announce ? undefined : "off"}>
                      {status.phase === "uploading" ? "Uploading file" : "Waiting for upload"}
                    </div>
                  )}
                </section>
              )}
            </div>
          );
        }) : <p className="empty">Import a source to track its progress here.</p>}
      </section>
    </>
  );
}
