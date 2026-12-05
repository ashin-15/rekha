"use client";

import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ID_PATTERN } from "../contract";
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
  catalog_import: "Backstage catalog",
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

export function EvidenceDialog({ id, versionId, credential, close, deleteSource }: CitationTarget & {
  credential?: string;
  close: () => void;
  deleteSource: (documentId: string) => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const removeButton = useRef<HTMLButtonElement>(null);
  const [evidence, setEvidence] = useState<Evidence>();
  const [failure, setFailure] = useState<string>();
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string>();

  useEffect(() => {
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

  useEffect(() => {
    const target = dialog.current;
    if (!target) return;
    const wideScreen = window.matchMedia("(min-width: 1280px)");
    const present = () => {
      const docked = wideScreen.matches;
      if (target.open && (target.dataset.docked === "true") === docked) return;
      if (target.open) {
        target.dataset.changingPresentation = "true";
        target.close();
      }
      target.dataset.docked = String(docked);
      if (docked) target.show();
      else target.showModal();
      closeButton.current?.focus();
    };
    present();
    wideScreen.addEventListener("change", present);
    return () => wideScreen.removeEventListener("change", present);
  }, []);

  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented || deleting) return;
      if (dialog.current?.dataset.docked === "true") {
        event.preventDefault();
        dialog.current.close();
      }
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [deleting]);

  async function remove() {
    if (!credential || !evidence || deleting) return;
    setDeleting(true);
    setDeleteError(undefined);
    try {
      await deleteSource(evidence.source.document_id);
    } catch (error) {
      setDeleteError(errorMessage(error));
    } finally {
      setDeleting(false);
    }
  }

  const sourceUrl = evidence && originalLink(evidence.source.source_url);
  return (
    <dialog className="citation-dialog" ref={dialog} onClose={(event) => {
      if (event.currentTarget.dataset.changingPresentation) {
        delete event.currentTarget.dataset.changingPresentation;
        if (event.currentTarget.open) return;
      }
      close();
    }} aria-labelledby="citation-heading"
      aria-describedby={confirming ? "delete-description" : undefined}
      onCancel={(event) => { if (deleting) event.preventDefault(); }}>
      <div className="dialog-header">
        <h2 id="citation-heading">{confirming ? "Delete source?" : "Source citation"}</h2>
        {!confirming && <form method="dialog"><button className="secondary dialog-close" type="submit" aria-label="Close" autoFocus ref={closeButton}><X size={18} aria-hidden="true" /></button></form>}
      </div>
      {confirming && evidence ? (
        <div className="citation-body">
          <p id="delete-description">Delete {evidence.source.title} and all its versions? The source will be removed from workspace results immediately. Cleanup runs in the background.</p>
          <div className="claim-citations">
            <button className="secondary" type="button" autoFocus disabled={deleting} onClick={() => {
              setConfirming(false);
              setDeleteError(undefined);
              requestAnimationFrame(() => removeButton.current?.focus());
            }}>Keep source</button>
            <button className="primary" type="button" disabled={deleting} onClick={remove}>Delete source</button>
          </div>
          {deleting && <p role="status">Deleting source…</p>}
          {deleteError && <p className="error" role="alert">{deleteError}</p>}
        </div>
      ) : failure ? <p className="error" role="alert">{failure}</p> : evidence ? (
        <div className="citation-body">
          <h3>{evidence.source.title}</h3>
          <p className="muted">{originLabels[evidence.source.origin]}</p>
          <blockquote>{evidence.quote}</blockquote>
          <dl className="locator">
            {evidence.locator.field_path && <>
              <dt>Field path</dt><dd>{evidence.locator.field_path}</dd>
            </>}
            <dt>Source version</dt><dd>{evidence.source.version_id}</dd>
            <dt>Lines</dt><dd>{evidence.locator.start_line}–{evidence.locator.end_line}</dd>
            <dt>Character range</dt><dd>{evidence.locator.start_char}–{evidence.locator.end_char} (end exclusive)</dd>
          </dl>
          {(sourceUrl || credential) && <div className="citation-actions">
            {sourceUrl && <a href={sourceUrl} rel="noreferrer noopener" target="_blank">Open original source (new tab)</a>}
            {credential && ID_PATTERN.test(evidence.source.document_id) && (
              <button className="secondary" type="button" ref={removeButton} onClick={() => setConfirming(true)}>
                Delete this source
              </button>
            )}
          </div>}
          <p className="sr-only" role="status">Citation loaded.</p>
        </div>
      ) : <p role="status" className="muted">Opening exact source version…</p>}
    </dialog>
  );
}
