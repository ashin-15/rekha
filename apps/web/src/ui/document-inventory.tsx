"use client";

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Check, Copy } from "lucide-react";

import { useEffect, useState } from "react";
import type { DocumentInventoryItem, DocumentPage } from "../contract";
import { errorMessage, workspaceRequest } from "./api";
import type { ReplacementTarget } from "./intake";
import { Hint } from "./hint";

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

export function DocumentInventory({ credential, remove, replace, onPendingChange }: {
  credential?: string;
  remove: (id: string) => Promise<void>;
  replace: (target: ReplacementTarget) => void;
  onPendingChange: (pending: boolean) => void;
}) {
  const [page, setPage] = useState<DocumentPage>();
  const [revision, setRevision] = useState(0);
  const [cursor, setCursor] = useState<string>();
  const [failure, setFailure] = useState("");
  const [pending, setPending] = useState(true);
  const [confirmId, setConfirmId] = useState<string>();
  const [deleting, setDeleting] = useState(false);
  const [now, setNow] = useState(Date.now);
  const [copyResult, setCopyResult] = useState<{ id: string; copied: boolean }>();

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
    setFailure("");
    try {
      await remove(id);
      setConfirmId(undefined);
    } catch (error) {
      setFailure(errorMessage(error));
      setDeleting(false);
    }
  }

  return (
    <section className="document-inventory" aria-labelledby="inventory-heading">
      <header>
        <h2 id="inventory-heading">Documents</h2>
      </header>
      <div className="inventory-copy-feedback" role="status">
        {copyResult && (copyResult.copied ? "Version ID copied." : <>Could not copy. Select this version ID to copy manually: <code>{copyResult.id}</code></>)}
      </div>
      {failure && <p className="error" role="alert">{failure}</p>}
      {pending && <p role="status">Loading documents…</p>}
      {page?.items.length === 0 && <p className="muted">No documents are visible in this workspace.</p>}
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
                    <code>{item.active_version_id.slice(0, 8)}</code>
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
                <TableCell>
                  {item.replacement_format && <button className="secondary inventory-action" type="button" disabled={deleting}
                    onClick={() => {
                      if (item.replacement_format) replace({ key: item.source_key, format: item.replacement_format });
                    }}>
                    Replace<span className="sr-only"> {item.title}</span>
                  </button>}
                  {item.can_delete && (confirmId === item.id ? (
                    <div role="group" aria-label={`Confirm deletion of ${item.title}`}>
                      <p>Delete this document and its versions?</p>
                      <button className="brief-link error" type="button" disabled={deleting} onClick={() => void deleteDocument(item.id)}>Confirm delete</button>
                      <button className="brief-link" type="button" disabled={deleting} onClick={() => setConfirmId(undefined)}>Cancel</button>
                    </div>
                  ) : <button className="secondary inventory-action" type="button" disabled={deleting} onClick={() => setConfirmId(item.id)}>
                    Delete<span className="sr-only"> {item.title}</span>
                  </button>)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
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
