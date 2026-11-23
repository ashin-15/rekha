"use client";

import { useRef, useState } from "react";
import type { EntityPage, RelatedWorkPage } from "../contract";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import type { CitationTarget } from "./evidence-dialog";
import { WorkbenchIcon } from "./workbench-icon";

type Association = RelatedWorkPage["items"][number];
const pageSize = "3";

function AssociationLabel({ item, entityId }: { item: Association; entityId: string }) {
  if ("title" in item) {
    return <><p className="muted">{item.type === "ticket_context" ? "Ticket" : "Decision"}</p><h3>{item.title}</h3></>;
  }
  const component = item.component_entity_id === entityId;
  const consumes = item.type === "consumes_api";
  const label = component
    ? (consumes ? "Consumes API" : "Provides API")
    : (consumes ? "Consumed by component" : "Provided by component");
  return <><h3>{label}</h3><code>{component ? item.api_entity_id : item.component_entity_id}</code></>;
}

export function RelatedWork({ entity, credential, openCitation }: {
  entity: EntityPage["items"][number];
  credential?: string;
  openCitation: (target: CitationTarget, trigger: HTMLButtonElement) => void;
}) {
  const [page, setPage] = useState<RelatedWorkPage>();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { start, cancel } = useLatestRequest();
  const more = useRef<HTMLButtonElement>(null);
  const refresh = useRef<HTMLButtonElement>(null);

  function restorePaginationFocus() {
    if (document.activeElement === more.current) refresh.current?.focus();
  }

  async function load(cursor?: string) {
    const signal = start();
    setPending(true);
    setFailure(undefined);
    if (!cursor) setPage(undefined);

    async function request(after?: string) {
      const query = new URLSearchParams({ limit: pageSize });
      if (after) query.set("cursor", after);
      const next = await workspaceRequest<RelatedWorkPage>(
        `entities/${encodeURIComponent(entity.id)}/related-work?${query}`, credential, signal,
      );
      if (next.entity_id !== entity.id || !Array.isArray(next.items)) throw new WorkspaceError(503);
      return next;
    }

    try {
      let append = Boolean(cursor);
      let result;
      try {
        result = await request(cursor);
      } catch (error) {
        if (signal.aborted || !cursor || !(error instanceof WorkspaceError) || error.status !== 422) throw error;
        restorePaginationFocus();
        setPage(undefined);
        append = false;
        result = await request();
      }
      if (!signal.aborted) {
        if (!result.next_cursor) restorePaginationFocus();
        setPage((previous) => append && previous
          ? { ...result, items: [...previous.items, ...result.items] } : result);
      }
    } catch (error) {
      if (!signal.aborted) {
        restorePaginationFocus();
        setPage(undefined);
        setFailure(errorMessage(error));
      }
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <details className="brief-map related-work" onToggle={(event) => {
      if (event.currentTarget.open) {
        void load();
      } else {
        cancel();
        setPage(undefined);
        setPending(false);
        setFailure(undefined);
      }
    }}>
      <summary>Related work for {entity.name}</summary>
      <div role="status">
        {pending ? <p className="muted">Loading related work…</p> : page?.items.length === 0
          ? <p className="empty">No visible related work.</p> : page
            ? <p className="sr-only">{page.items.length} related work items shown.</p> : null}
      </div>
      {failure ? <p className="error" role="alert">{failure}</p> : null}
      {page?.items.length ? (
        <ul className="results-list">
          {page.items.map((item) => (
            <li key={`${item.type}:${item.evidence_id}`} className="hit">
              <AssociationLabel item={item} entityId={entity.id} />
              <button type="button" className="citation" onClick={(event) => openCitation(
                { id: item.evidence_id }, event.currentTarget,
              )}>
                Open related citation <WorkbenchIcon name="arrow" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <div className="claim-citations">
        {page?.next_cursor ? <button className="secondary" type="button" ref={more} aria-disabled={pending}
          onClick={() => { if (!pending) void load(page.next_cursor ?? undefined); }}>More related work</button> : null}
        <button className="secondary" type="button" ref={refresh} aria-disabled={pending}
          onClick={() => { if (!pending) void load(); }}>{failure ? "Retry related work" : "Refresh related work"}</button>
      </div>
    </details>
  );
}
