"use client";

import { useRef, useState } from "react";
import type { ImpactAnalysis, Issue, IssuePage } from "../contract";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import { loadEvidence, type CitationTarget } from "./evidence-dialog";

type OpenCitation = (target: CitationTarget, trigger: HTMLButtonElement) => void;
type Scope = ImpactAnalysis["edges"][number]["scope"];

function inScope(scope: Scope, analysis: ImpactAnalysis) {
  const asOf = Date.parse(analysis.as_of);
  return scope.environment === analysis.environment
    && (scope.effective_from === null || Date.parse(scope.effective_from) <= asOf)
    && (scope.effective_to === null || asOf < Date.parse(scope.effective_to));
}

async function scopedFindings(
  page: IssuePage, analysis: ImpactAnalysis, affectedIds: string[],
  credential: string | undefined, signal: AbortSignal,
) {
  const entityIds = new Set([analysis.root_entity_id, ...affectedIds]);
  const pathEdgeIds = new Set(analysis.paths.flatMap(({ edge_ids }) => edge_ids));
  const evidenceIds = new Set([
    ...analysis.edges.filter(({ id }) => pathEdgeIds.has(id)).flatMap(({ evidence_ids }) => evidence_ids),
    ...analysis.owners.filter(({ entity_id }) => entityIds.has(entity_id)).flatMap(({ evidence_ids }) => evidence_ids),
  ]);
  const directlyScoped = page.items.filter((issue) => {
    if (issue.review_status !== "open") return false;
    switch (issue.kind) {
      case "conflict":
        return issue.claims.every(({ subject_entity_id, scope }) =>
          entityIds.has(subject_entity_id) && inScope(scope, analysis));
      case "edge_review":
        return (entityIds.has(issue.edge.from_entity_id) || entityIds.has(issue.edge.to_entity_id))
          && inScope(issue.edge.scope, analysis);
      case "ownership_gap":
        return analysis.environment === issue.environment && entityIds.has(issue.entity_id);
      case "freshness":
        return issue.evidence_ids.some((id) => evidenceIds.has(id));
    }
  });
  const unmatchedFreshness = page.items.filter((issue) =>
    issue.kind === "freshness" && issue.review_status === "open" && !directlyScoped.includes(issue));
  if (!unmatchedFreshness.length || !evidenceIds.size) return directlyScoped;

  // Review dates and supersession apply to the entire document version.
  const sources = await Promise.allSettled([...evidenceIds].map((id) =>
    loadEvidence({ id }, credential, signal)));
  const versionIds = new Set(sources.flatMap((result) =>
    result.status === "fulfilled" ? [result.value.source.version_id] : []));
  const verified = await Promise.all(unmatchedFreshness.map(async (issue) => {
    if (issue.kind !== "freshness") return false;
    const citations = await Promise.allSettled(issue.evidence_ids.map((id) =>
      loadEvidence({ id }, credential, signal)));
    return citations.some((result) => result.status === "fulfilled"
      && versionIds.has(result.value.source.version_id));
  }));
  const matched = new Set([...directlyScoped, ...unmatchedFreshness.filter((_, index) => verified[index])]);
  return page.items.filter((issue) => matched.has(issue));
}

const headings: Record<Issue["kind"], string> = {
  conflict: "Conflicting guidance",
  freshness: "Source freshness",
  edge_review: "Dependency awaiting review",
  ownership_gap: "Missing owner",
};

function findingCitations(issue: Issue) {
  if (issue.kind === "conflict") {
    return issue.claims.map(({ evidence_id, value }) => ({
      id: evidence_id,
      label: `Open passage for ${value}`,
    }));
  }
  const ids = issue.kind === "edge_review" ? issue.edge.evidence_ids : issue.evidence_ids;
  return ids.map((id, index) => ({
    id,
    label: ids.length === 1 ? "Open finding passage" : `Open finding passage ${index + 1}`,
  }));
}

type FindingsState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; findings: Issue[]; cursor: string | null; page: number };

export function CitedChangeBrief({ analysis, affectedIds, credential, open }: {
  analysis: ImpactAnalysis;
  affectedIds: string[];
  credential?: string;
  open: OpenCitation;
}) {
  const [state, setState] = useState<FindingsState>({ status: "idle" });
  const { start } = useLatestRequest();
  const loadButton = useRef<HTMLButtonElement>(null);

  async function load(cursor?: string, page = 1) {
    if (state.status === "loading") return;
    setState({ status: "loading" });
    const signal = start();
    const params = new URLSearchParams({ status: "open", limit: "20", include_ownership_gaps: "true" });
    if (cursor) params.set("cursor", cursor);
    try {
      const result = await workspaceRequest<IssuePage>(`issues?${params}`, credential, signal);
      const findings = await scopedFindings(result, analysis, affectedIds, credential, signal);
      if (!signal.aborted) {
        setState({
          status: "ready",
          findings,
          cursor: result.next_cursor,
          page,
        });
      }
    } catch (error) {
      if (!signal.aborted) setState({ status: "error", message: errorMessage(error) });
    }
  }

  const ready = state.status === "ready" ? state : undefined;
  const loading = state.status === "loading";
  return (
    <section className="brief-scope brief-findings" aria-labelledby="brief-findings-heading">
      <h3 id="brief-findings-heading">Open findings for this change</h3>
      <p className="hint">Matches the analyzed systems and change scope. Freshness findings cover source versions cited in the impact analysis. Findings without a verified link may be missing.</p>
      <div className="brief-findings-actions">
        <button ref={loadButton} type="button" className="secondary" aria-disabled={loading} onClick={() => void load()}>
          {ready ? "Refresh findings" : "Load open findings"}
        </button>
        {ready?.cursor && (
          <button type="button" className="secondary" onClick={() => {
            loadButton.current?.focus();
            if (ready.cursor) void load(ready.cursor, ready.page + 1);
          }}>Next findings page</button>
        )}
      </div>
      {loading && <p className="hint">Loading findings…</p>}
      <p role="status" className="hint">
        {ready && (ready.findings.length
          ? `Findings page ${ready.page} loaded.`
          : `No matching open findings on page ${ready.page}.`)}
      </p>
      {state.status === "error" && <p className="error" role="alert">{state.message}</p>}
      {ready?.cursor && <p className="impact-cutoff">Coverage is partial. More open findings are available.</p>}
      {ready && ready.findings.length > 0 && (
        <ul className="results-list">
          {ready.findings.map((issue) => (
            <li className="brief-finding" key={issue.id}>
              <h4>{headings[issue.kind]}</h4>
              <p>{issue.message}</p>
              <div className="claim-citations">
                {findingCitations(issue).map(({ id, label }, index) => (
                  <button className="citation" type="button" key={`${id}-${index}`}
                    onClick={(event) => open({ id }, event.currentTarget)}>{label}</button>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
