"use client";

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Check, Copy, Sparkles, Trash2 } from "lucide-react";

import { useEffect, useRef, useState } from "react";
import type { AiSettings, DocumentInventoryItem, DocumentPage, DocumentSummary } from "../contract";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import type { ReplacementTarget } from "./intake";
import { Hint } from "./hint";
import { CitationButton } from "./grounded-answer";
import type { CitationTarget } from "./evidence-dialog";

function relativeTime(timestamp: string, now: number) {
  const seconds = Math.max(0, Math.floor((now - new Date(timestamp).getTime()) / 1000));
  if (!Number.isFinite(seconds)) return "Unknown time";
  if (seconds < 60) return "Just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 2592000) return `${Math.floor(seconds / 86400)}d ago`;
  if (seconds < 31536000) return `${Math.floor(seconds / 2592000)}mo ago`;
  return `${Math.floor(seconds / 31536000)}y ago`;
}

const originLabels = {
  markdown_upload: "Markdown",
  text_upload: "Plain text",
  ticket_import: "Ticket export",
  message_import: "Message export",
  catalog_import: "Backstage catalog",
  webdav: "WebDAV",
} satisfies Record<DocumentInventoryItem["origin"], string>;

const statusLabels = {
  indexed: "Indexed",
  indexing: "Indexing",
  failed: "Indexing failed",
  unavailable: "Unavailable",
} satisfies Record<DocumentInventoryItem["status"], string>;

export function DocumentInventory({ credential, remove, replace, clearImported, clearDisabled, onPendingChange, live, openCitation }: {
  credential?: string;
  remove: (id: string) => Promise<void>;
  replace: (target: ReplacementTarget) => void;
  clearImported?: () => void;
  clearDisabled: boolean;
  onPendingChange: (pending: boolean) => void;
  live: boolean;
  openCitation: (target: CitationTarget, trigger: HTMLButtonElement) => void;
}) {
  const [page, setPage] = useState<DocumentPage>();
  const [revision, setRevision] = useState(0);
  const [cursor, setCursor] = useState<string>();
  const [failure, setFailure] = useState("");
  const [pending, setPending] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<DocumentInventoryItem>();
  const [deleteFailure, setDeleteFailure] = useState("");
  const deleteDialog = useRef<HTMLDialogElement>(null);
  const [deleting, setDeleting] = useState(false);
  const [now, setNow] = useState(Date.now);
  const [copyResult, setCopyResult] = useState<{ id: string; copied: boolean }>();
  const [summaryProvider, setSummaryProvider] = useState<"Gemini" | "Groq">();
  const [summaryTarget, setSummaryTarget] = useState<DocumentInventoryItem>();
  const [summary, setSummary] = useState<DocumentSummary>();
  const [summaryFailure, setSummaryFailure] = useState<number>();
  const summaryHeading = useRef<HTMLHeadingElement>(null);
  const summaryTrigger = useRef<HTMLButtonElement>(null);
  const { start: startSummary, cancel: cancelSummary } = useLatestRequest();

  useEffect(() => {
    if (!live) return;
    const controller = new AbortController();
    void workspaceRequest<AiSettings>("ai/settings", credential, controller.signal).then(
      (settings) => { if (!controller.signal.aborted) {
          setSummaryProvider(settings.groq_available ? "Groq" : settings.gemini_deployment_available || (settings.available && settings.enabled) ? "Gemini" : undefined);
        } },
      () => {},
    );
    return () => controller.abort();
  }, [live, credential]);

  async function summarize(item: DocumentInventoryItem, trigger?: HTMLButtonElement) {
    const versionId = item.active_version_id;
    if (!versionId) return;
    const signal = startSummary();
    if (trigger) summaryTrigger.current = trigger;
    setSummaryTarget(item);
    setSummary(undefined);
    setSummaryFailure(undefined);
    if (trigger) requestAnimationFrame(() => summaryHeading.current?.focus());
    try {
      const result = await workspaceRequest<DocumentSummary>(`documents/${encodeURIComponent(item.id)}/summary`, credential, signal,
        { version_id: versionId });
      if (result.version_id !== versionId || result.highlights.some((excerpt) =>
        excerpt.source.version_id !== versionId || excerpt.source.document_id !== item.id)) {
        throw new WorkspaceError(409);
      }
      if (!signal.aborted) setSummary(result);
    } catch (error) {
      if (!signal.aborted) setSummaryFailure(error instanceof WorkspaceError ? error.status : 503);
    }
  }

  function closeSummary() {
    cancelSummary();
    setSummaryTarget(undefined);
    summaryTrigger.current?.focus();
  }

  const canClear = page?.items.some((item) => item.can_delete && item.origin !== "webdav") || Boolean(page?.next_cursor);

  useEffect(() => {
    const target = deleteDialog.current;
    if (deleteTarget && target && !target.open) target.showModal();
  }, [deleteTarget]);

  useEffect(() => {
    onPendingChange(pending || deleting);
  }, [pending, deleting, onPendingChange]);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!copyResult?.copied) return;
    const timer = window.setTimeout(() => setCopyResult(undefined), 3000);
    return () => window.clearTimeout(timer);
  }, [copyResult]);

  async function copyVersion(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      setCopyResult({ id, copied: true });
    } catch {
      setCopyResult({ id, copied: false });
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    const query = new URLSearchParams({ limit: "25" });
    if (cursor) query.set("cursor", cursor);
    void workspaceRequest<DocumentPage>(`documents?${query}`, credential, controller.signal).then(
      (result) => {
        if (controller.signal.aborted) return;
        setPage((previous) => cursor && previous ? {
          items: [...previous.items, ...result.items],
          next_cursor: result.next_cursor,
        } : result);
      },
      (error: unknown) => {
        if (!controller.signal.aborted) setFailure(errorMessage(error));
      },
    ).finally(() => {
      if (!controller.signal.aborted) setPending(false);
    });
    return () => controller.abort();
  }, [credential, cursor, revision]);

  async function deleteDocument(id: string) {
    if (deleting) return;
    setDeleting(true);
    setDeleteFailure("");
    try {
      await remove(id);
      deleteDialog.current?.close();
      requestAnimationFrame(() => document.getElementById("inventory-heading")?.focus());
    } catch (error) {
      setDeleteFailure(errorMessage(error));
      setDeleting(false);
    }
  }

  return (
    <section className="document-inventory" aria-labelledby="inventory-heading">
      <header>
        <h2 id="inventory-heading" tabIndex={-1}>Documents</h2>
        {clearImported && (
          <Button type="button" variant="outline" disabled={clearDisabled || pending || deleting || !canClear}
            onClick={clearImported}>Clear imported documents</Button>
        )}
      </header>
      <div className="inventory-copy-feedback" role="status">
        {copyResult && (copyResult.copied ? "Version ID copied." : <>Could not copy. Select this version ID to copy manually: <code>{copyResult.id}</code></>)}
      </div>
      {failure && <p className="error" role="alert">{failure}</p>}
      {pending && <p role="status">Loading documents…</p>}
      {page?.items.length === 0 && <p className="muted">No documents are visible in this workspace.</p>}
      {summaryTarget && (
        <section className="webdav-settings document-highlights" aria-labelledby="document-highlights-heading">
          <div className="document-highlights-header">
            <h3 id="document-highlights-heading" tabIndex={-1} ref={summaryHeading}>{summaryTarget.title}</h3>
            <Button type="button" variant="ghost" onClick={closeSummary}>Close highlights</Button>
          </div>
          <p className="muted">{summary?.provider === "gemini" ? "Gemini" : summary?.provider === "groq" ? "Groq" : summaryProvider} highlights from the indexed excerpts reviewed</p>
          {!summary && summaryFailure === undefined && <p role="status">Selecting cited highlights…</p>}
          {summaryFailure !== undefined && <>
            <p className="error" role="alert">{summaryFailure === 409 ? "This document changed. Refresh the inventory to summarize the current version."
              : summaryFailure === 404 ? "This document is no longer available." : "AI could not summarize this document. Try again."}</p>
            {summaryFailure !== 404 && summaryFailure !== 409 && <Button type="button" variant="outline" onClick={() => void summarize(summaryTarget)}>Retry summary</Button>}
          </>}
          {summary?.highlights.length === 0 && <p role="status">There was insufficient indexed evidence to select highlights.</p>}
          {!!summary?.highlights.length && <ul className="results-list">
            {summary.highlights.map((highlight) => <li className="answer-claim" key={highlight.id}>
              <p>{highlight.quote}</p><CitationButton evidence={highlight} open={openCitation} />
            </li>)}
          </ul>}
        </section>
      )}
      {!!page?.items.length && (
        <Table className="inventory-table">
          <TableHeader><TableRow><TableHead scope="col">Document</TableHead><TableHead scope="col">Origin</TableHead><TableHead scope="col">Active version</TableHead><TableHead scope="col">Status</TableHead><TableHead scope="col">Actions</TableHead></TableRow></TableHeader>
          <TableBody>
            {page.items.map((item) => (
              <TableRow key={item.id}>
                <th scope="row">{item.title}<small>{item.source_key}</small></th>
                <TableCell>{originLabels[item.origin]}</TableCell>
                <TableCell>
                  {item.active_version_id ? <div className="inventory-version">
                    <code>{item.active_version_id.slice(0, 8)}{item.active_version_id.length > 8 ? "..." : ""}</code>
                    <Hint content={copyResult?.id === item.active_version_id && copyResult.copied ? "Copied" : "Copy full version ID"}>
                      <button type="button" className="hub-icon-button inventory-copy" aria-label={`Copy version ID for ${item.title}`}
                        onClick={() => void copyVersion(item.active_version_id!)}>
                        {copyResult?.id === item.active_version_id && copyResult.copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
                      </button>
                    </Hint>
                  </div> : <span className="muted">None</span>}
                  {item.indexed_at && <small><Hint content={new Date(item.indexed_at).toLocaleString("en-GB")}>
                    <time className="inventory-time" tabIndex={0} dateTime={item.indexed_at}>{relativeTime(item.indexed_at, now)}</time>
                  </Hint></small>}
                </TableCell>
                <TableCell data-index-status={item.status}>{statusLabels[item.status]}</TableCell>
                <TableCell><div className="inventory-actions">
                  {summaryProvider && item.status === "indexed" && item.active_version_id &&
                    <Hint content={`Summarize with ${summaryProvider}`} describe={false}>
                      <button className="hub-icon-button" type="button" aria-label={`Summarize ${item.title} with ${summaryProvider}`}
                        onClick={(event) => void summarize(item, event.currentTarget)}><Sparkles size={16} aria-hidden="true" /></button>
                    </Hint>}
                  {item.replacement_format && <button className="inventory-replace" type="button" disabled={deleting}
                    onClick={() => {
                      if (item.replacement_format) replace({ key: item.source_key, format: item.replacement_format });
                    }}>
                    Replace<span className="sr-only"> {item.title}</span>
                  </button>}
                  {item.can_delete && <Hint content={`Delete ${item.title}`} describe={false}>
                    <button className="hub-icon-button inventory-delete" type="button" disabled={deleting}
                      aria-label={`Delete ${item.title}`} onClick={() => {
                        setDeleteFailure("");
                        setDeleteTarget(item);
                      }}><Trash2 size={15} aria-hidden="true" /></button>
                  </Hint>}
                </div></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <dialog ref={deleteDialog} className="inventory-delete-dialog" aria-labelledby="inventory-delete-heading"
        aria-describedby="inventory-delete-description" closedby={deleting ? "none" : "closerequest"}
        onCancel={(event) => { if (deleting) event.preventDefault(); }}
        onClose={() => { setDeleteTarget(undefined); setDeleteFailure(""); }}>
        <h1 id="inventory-delete-heading">Delete document?</h1>
        <p id="inventory-delete-description">Delete <strong>{deleteTarget?.title}</strong> and all its versions?
          {" "}The document will be removed from workspace results. Cleanup continues in the background.</p>
        {deleteFailure && <p className="error" role="alert">{deleteFailure}</p>}
        {deleting && <p role="status">Deleting document…</p>}
        <div className="inventory-dialog-actions">
          <form method="dialog"><button className="secondary" type="submit" disabled={deleting} autoFocus>Cancel</button></form>
          <button className="inventory-confirm-delete" type="button" disabled={deleting || !deleteTarget}
            onClick={() => { if (deleteTarget) void deleteDocument(deleteTarget.id); }}>Delete</button>
        </div>
      </dialog>
      {page?.next_cursor && (
        <Button type="button" variant="outline" size="lg" disabled={pending || deleting} onClick={() => {
          setPending(true);
          setFailure("");
          setCursor(page.next_cursor ?? undefined);
          setRevision((value) => value + 1);
        }}>Load more documents</Button>
      )}
    </section>
  );
}
