"use client";

import { Button } from "@/components/ui/button";

import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { Evidence, Issue, IssueFilters, IssuePage, Review, ReviewRequest } from "../contract";
import { WorkbenchIcon } from "./workbench-icon";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { loadEvidence } from "./evidence-dialog";
import type { CitationTarget } from "./evidence-dialog";

type EvidenceProps = { credential?: string; open: (target: CitationTarget, trigger: HTMLButtonElement) => void };

const kinds = {
  conflict: "Conflict candidate",
  freshness: "Freshness",
  edge_review: "Edge review",
  ownership_gap: "Missing owner",
} satisfies Record<Issue["kind"], string>;

const statuses = { open: "Open", accepted: "Accepted", rejected: "Rejected" };
const freshnessRules = {
  review_due: "Review due",
  superseded: "Superseded",
  linked_system_changed: "Linked system changed",
  owner_confirmed_obsolete: "Owner confirmed obsolete",
};
const dateTime = new Intl.DateTimeFormat("en", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
});

function UtcTime({ value }: { value: string }) {
  return <time dateTime={value}>{dateTime.format(new Date(value))} UTC</time>;
}

function Scope({ scope }: { scope: Extract<Issue, { kind: "conflict" }>["claims"][number]["scope"] }) {
  return (
    <dl className="locator finding-scope">
      <dt>Environment</dt><dd>{scope.environment}</dd>
      <dt>Effective from</dt><dd>{scope.effective_from ? <UtcTime value={scope.effective_from} /> : "No start date"}</dd>
      <dt>Effective until</dt><dd>{scope.effective_to ? <UtcTime value={scope.effective_to} /> : "No end date"}</dd>
    </dl>
  );
}

function findingEvidence(issue: Issue) {
  if (issue.kind === "conflict") return issue.claims.map((claim) => claim.evidence_id);
  return issue.kind === "edge_review" ? issue.edge.evidence_ids : issue.evidence_ids;
}

function ReviewForm({ issueId, credential, reviewed }: {
  issueId: string;
  credential?: string;
  reviewed: (status: "accepted" | "rejected") => void;
}) {
  const id = useId();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const [unavailable, setUnavailable] = useState(false);
  const { start } = useLatestRequest();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || unavailable) return;
    const data = new FormData(event.currentTarget);
    const decision = data.get("decision");
    const reason = String(data.get("reason") ?? "").trim();
    if ((decision !== "accept" && decision !== "reject") || !reason) {
      setFailure("Choose a decision and enter a reason.");
      return;
    }
    setPending(true);
    setFailure(undefined);
    const signal = start();
    const body: ReviewRequest = { decision, reason };
    try {
      const review = await workspaceRequest<Review>(`issues/${encodeURIComponent(issueId)}/reviews`, credential, signal, body);
      if (review.issue_id !== issueId || review.decision !== decision) throw new WorkspaceError(503);
      if (!signal.aborted) reviewed(review.decision === "accept" ? "accepted" : "rejected");
    } catch (error) {
      if (!signal.aborted) {
        setFailure(errorMessage(error));
        if (error instanceof WorkspaceError && [403, 404, 409].includes(error.status)) setUnavailable(true);
      }
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <form className="finding-review" method="post" aria-labelledby={id + "-heading"} onSubmit={submit}>
      <h4 id={id + "-heading"}>Review finding</h4>
      <div className="finding-form-fields">
        <div>
          <label htmlFor={id + "-decision"}>Decision (required)</label>
          <select name="decision" id={id + "-decision"} defaultValue="" required disabled={pending || unavailable}>
            <option value="" disabled>Choose a decision</option>
            <option value="accept">Accept finding</option>
            <option value="reject">Reject finding</option>
          </select>
        </div>
        <div>
          <label htmlFor={id + "-reason"}>Reason (required)</label>
          <textarea name="reason" id={id + "-reason"} rows={2} maxLength={1000} required disabled={pending || unavailable} />
        </div>
      </div>
      <Button size="lg" type="submit" disabled={pending || unavailable}>{pending ? "Recording review…" : "Record review"}</Button>
      {failure && <p className="error" role="alert">{failure}</p>}
    </form>
  );
}

function FindingDetails({ issue, credential, open, reviewed }: EvidenceProps & {
  issue: Issue;
  reviewed: (status: "accepted" | "rejected") => void;
}) {
  const [passages, setPassages] = useState<PromiseSettledResult<Evidence>[]>();

  useEffect(() => {
    const controller = new AbortController();
    void Promise.allSettled(findingEvidence(issue).map((id) => loadEvidence({ id }, credential, controller.signal)))
      .then((results) => {
        if (!controller.signal.aborted) setPassages(results);
      });
    return () => controller.abort();
  }, [issue, credential]);

  return (
    <div className="finding-details">
      {issue.kind === "freshness" && (
        <dl className="locator finding-scope">
          <dt>Freshness rule</dt><dd>{freshnessRules[issue.rule]}</dd>
          {issue.review_due_at && <><dt>Review due</dt><dd><UtcTime value={issue.review_due_at} /></dd></>}
        </dl>
      )}
      {issue.kind === "edge_review" && <Scope scope={issue.edge.scope} />}
      {issue.kind === "ownership_gap" && <p className="hint">This passage identifies the system. The finding checks for active ownership across its production workspace.</p>}
      {passages === undefined ? <p role="status">Loading cited evidence…</p> :
        passages.length === 0 ? <p className="error">Cited evidence is unavailable.</p> : (
          <div className={issue.kind === "conflict" ? "finding-comparison" : undefined}>
            {passages.map((result, index) => {
              const claim = issue.kind === "conflict" ? issue.claims[index] : undefined;
              if (result.status === "rejected") {
                return <p key={index} className="error">Cited passage {index + 1} is unavailable.</p>;
              }
              const evidence = result.value;
              return (
                <div key={index} className="finding-passage">
                  <h4>{evidence.source.title}</h4>
                  {claim && (
                    <p className="conflict-source"><span>Source document</span> <code>{evidence.source.document_id}</code></p>
                  )}
                  {claim && <><p className="finding-value">{claim.value}</p><Scope scope={claim.scope} /></>}
                  <blockquote>{evidence.quote}</blockquote>
                  <button className="citation" type="button" onClick={(event) => open({ id: evidence.id, versionId: evidence.source.version_id }, event.currentTarget)}>
                    Open citation<span className="sr-only"> from {evidence.source.title}</span><WorkbenchIcon name="arrow" />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      {issue.review_status === "open" && !!passages?.length && passages.every((item) => item.status === "fulfilled") && (
        <ReviewForm issueId={issue.id} credential={credential} reviewed={reviewed} />
      )}
    </div>
  );
}

function Finding({ issue, credential, open, reviewed }: EvidenceProps & {
  issue: Issue;
  reviewed: (status: "accepted" | "rejected") => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const id = useId();
  return (
    <article className="finding" data-kind={issue.kind} data-review={issue.review_status} aria-labelledby={id}>
      <div className="finding-summary">
        <div className="finding-meta"><span>{kinds[issue.kind]}</span><strong>{statuses[issue.review_status]}</strong></div>
        <h3 id={id}>{issue.message}</h3>
        <p className="hint">Rule <code>{issue.rule_id}</code></p>
      </div>
      <details onToggle={(event) => setExpanded(event.currentTarget.open)}>
        <summary>{issue.kind === "conflict" ? "Compare passages" : "Inspect evidence"}<span className="sr-only"> for {issue.message}</span></summary>
        {expanded && <FindingDetails issue={issue} credential={credential} open={open} reviewed={reviewed} />}
      </details>
    </article>
  );
}

const initialFilters: IssueFilters = { limit: 2, include_ownership_gaps: true };

async function loadPage(filters: IssueFilters, credential: string | undefined, signal: AbortSignal) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  return workspaceRequest<IssuePage>(`issues?${params}`, credential, signal);
}

export function FindingsDesk({ credential, open, initialKind }: EvidenceProps & {
  initialKind?: IssueFilters["kind"];
}) {
  const [page, setPage] = useState<IssuePage>();
  const [filters, setFilters] = useState<IssueFilters>(() => ({ ...initialFilters, kind: initialKind, status: initialKind ? "open" : undefined }));
  const [pending, setPending] = useState(true);
  const [failure, setFailure] = useState<string>();
  const [notice, setNotice] = useState<string>();
  const statusMessage = useRef<HTMLParagraphElement>(null);
  const activeRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    activeRequest.current?.abort();
    activeRequest.current = controller;
    setPending(true);
    setFailure(undefined);
    setPage(undefined);
    setNotice(undefined);
    void loadPage({ ...initialFilters, kind: initialKind, status: initialKind ? "open" : undefined }, credential, controller.signal).then(
      (result) => { if (!controller.signal.aborted) setPage(result); },
      (error: unknown) => { if (!controller.signal.aborted) setFailure(errorMessage(error)); },
    ).finally(() => { if (!controller.signal.aborted) setPending(false); });
    return () => { controller.abort(); activeRequest.current?.abort(); };
  }, [credential, initialKind]);

  async function update(next: IssueFilters, cursor?: string) {
    setPending(true);
    setFailure(undefined);
    setNotice(undefined);
    if (!cursor) setPage(undefined);
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    const signal = controller.signal;
    try {
      const result = await loadPage({ ...next, cursor }, credential, signal);
      if (!signal.aborted) setPage((previous) => cursor && previous ? {
        items: [...previous.items, ...result.items],
        next_cursor: result.next_cursor,
      } : result);
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  function changeFilters(next: IssueFilters) {
    setFilters(next);
    void update(next);
  }

  function reviewed(issueId: string, status: "accepted" | "rejected") {
    activeRequest.current?.abort();
    setPending(false);
    statusMessage.current?.focus();
    setNotice(`Review recorded. Finding ${status}.`);
    setPage((previous) => previous && {
      items: previous.items.flatMap((issue) => issue.id !== issueId ? [issue] :
        filters.status && filters.status !== status ? [] : [{ ...issue, review_status: status }]),
      // Cursors are tied to the prior issue set. Refresh to reload it.
      next_cursor: null,
    });
  }

  return (
    <section className="result-area findings" aria-labelledby="findings-heading">
      <h2 id="findings-heading">Documentation findings</h2>
      <search aria-label="Filter findings">
        <div className="finding-filters">
          <div>
            <label htmlFor="finding-kind">Finding type</label>
            <select id="finding-kind" name="kind" value={filters.kind ?? ""} onChange={(event) => changeFilters({ ...filters, kind: (event.target.value || undefined) as IssueFilters["kind"] })}>
              <option value="">All types</option>
              {Object.entries(kinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="finding-status">Review status</label>
            <select id="finding-status" name="status" value={filters.status ?? ""} onChange={(event) => changeFilters({ ...filters, status: (event.target.value || undefined) as IssueFilters["status"] })}>
              <option value="">Any status</option>
              {Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <p className="hint" role="status" ref={statusMessage} tabIndex={-1}>{notice ?? (pending ? "Loading findings…" : page ? (
            page.items.length ? `${page.items.length} ${page.items.length === 1 ? "finding" : "findings"} shown` : "No findings match these filters."
          ) : "")}</p>
        </div>
      </search>
      {failure && <p className="error" role="alert">{failure}</p>}
      {failure && <Button variant="outline" size="lg" type="button" onClick={() => void update(filters)}>Retry findings</Button>}
      <div aria-busy={pending}>
        {page?.items.map((issue) => <Finding key={issue.id} issue={issue} credential={credential} open={open}
          reviewed={(status) => reviewed(issue.id, status)} />)}
        {page && <Button variant="outline" size="lg" type="button" disabled={pending} onClick={() => void update(filters)}>Refresh findings</Button>}
        {page?.next_cursor && <Button variant="outline" size="lg" type="button" disabled={pending}
          onClick={() => void update(filters, page.next_cursor ?? undefined)}>Load more findings</Button>}
      </div>
    </section>
  );
}
