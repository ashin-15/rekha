"use client";

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";

import { useEffect, useState } from "react";
import type { DocumentInventoryItem, DocumentPage } from "../contract";
import { errorMessage, workspaceRequest } from "./api";
import type { ReplacementTarget } from "./intake";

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

export function DocumentInventory({ credential, remove, replace }: {
  credential?: string;
  remove: (id: string) => Promise<void>;
  replace: (target: ReplacementTarget) => void;
}) {
  const [page, setPage] = useState<DocumentPage>();
  const [revision, setRevision] = useState(0);
  const [cursor, setCursor] = useState<string>();
  const [failure, setFailure] = useState("");
  const [pending, setPending] = useState(true);
  const [confirmId, setConfirmId] = useState<string>();
  const [deleting, setDeleting] = useState(false);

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

  function refresh() {
    setPage(undefined);
    setPending(true);
    setFailure("");
    setCursor(undefined);
    setRevision((value) => value + 1);
  }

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
        <button type="button" className="brief-link" disabled={pending || deleting} onClick={refresh}>Refresh documents</button>
      </header>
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
                  {item.active_version_id ? <code>{item.active_version_id}</code> : <span className="muted">None</span>}
                  {item.indexed_at && <small><time dateTime={item.indexed_at}>{new Date(item.indexed_at).toLocaleString()}</time></small>}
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
