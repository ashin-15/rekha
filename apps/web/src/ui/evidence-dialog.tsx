"use client";

import { useEffect, useRef, useState } from "react";
import type { Evidence } from "../contract";
import { errorMessage, WorkspaceError, workspaceRequest } from "./api";
export type CitationTarget = { id: string; versionId?: string };

export async function loadEvidence(
  { id, versionId }: CitationTarget, credential: string | undefined, signal: AbortSignal,
) {
  const result = await workspaceRequest<Evidence>(`evidence/${encodeURIComponent(id)}`, credential, signal);
  // Impact and finding references carry immutable evidence IDs without a separate version ID.
  if (result.id !== id || !result.source?.version_id || (versionId !== undefined && result.source.version_id !== versionId)) {
    throw new WorkspaceError(404);
  }
  return result;
}

const originLabels: Record<Evidence["source"]["origin"], string> = {
  markdown_upload: "Markdown upload",
  text_upload: "Plain text upload",
  ticket_import: "Ticket export",
  message_import: "Message export",
};

function originalLink(value: string | null): string | undefined {
  if (!value) return;
  try {
    const url = new URL(value);
    if ((url.protocol === "https:" || url.protocol === "http:") && !url.username && !url.password) {
      return url.href;
    }
  } catch {
    return;
  }
}

export function EvidenceDialog({ id, versionId, credential, close }: CitationTarget & { credential?: string; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [evidence, setEvidence] = useState<Evidence>();
  const [failure, setFailure] = useState<string>();

  useEffect(() => {
    const target = dialog.current;
    if (target && !target.open) target.showModal();
    const controller = new AbortController();
    async function load() {
      try {
        const result = await loadEvidence({ id, versionId }, credential, controller.signal);
        if (!controller.signal.aborted) setEvidence(result);
      } catch (error) {
        if (!controller.signal.aborted) setFailure(errorMessage(error));
      }
    }
    void load();
    return () => controller.abort();
  }, [credential, id, versionId]);

  const sourceUrl = evidence && originalLink(evidence.source.source_url);
  return (
    <dialog className="citation-dialog" ref={dialog} onClose={close} aria-labelledby="citation-heading">
      <div className="dialog-header">
        <h2 id="citation-heading">Source citation</h2>
        <form method="dialog"><button className="secondary" type="submit" autoFocus>Close</button></form>
      </div>
      {failure ? <p className="error" role="alert">{failure}</p> : evidence ? (
        <div className="citation-body">
          <h3>{evidence.source.title}</h3>
          <p className="muted">{originLabels[evidence.source.origin]}</p>
          <blockquote>{evidence.quote}</blockquote>
          <dl className="locator">
            <dt>Source version</dt><dd>{evidence.source.version_id}</dd>
            <dt>Lines</dt><dd>{evidence.locator.start_line}–{evidence.locator.end_line}</dd>
            <dt>Character range</dt><dd>{evidence.locator.start_char}–{evidence.locator.end_char} (end exclusive)</dd>
          </dl>
          {sourceUrl && <a href={sourceUrl} rel="noreferrer noopener" target="_blank">Open original source (new tab)</a>}
          <p className="sr-only" role="status">Citation loaded.</p>
        </div>
      ) : <p role="status" className="muted">Opening exact source version…</p>}
    </dialog>
  );
}
