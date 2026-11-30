"use client";

import { useEffect, useState } from "react";
import { CircleCheck, Clock, GitBranch, ShieldAlert, UserRoundSearch } from "lucide-react";
import type { WorkspaceSummary } from "../contract";
import { errorMessage, workspaceRequest } from "./api";
import { JobStatus } from "./intake";

const findings = [
  ["conflict", "Open conflicts", ShieldAlert],
  ["freshness", "Open freshness findings", Clock],
  ["edge_review", "Open edge reviews", GitBranch],
  ["ownership_gap", "Open ownership gaps", UserRoundSearch],
] as const;

type FindingKind = (typeof findings)[number][0];

export function OverviewSummary({ credential, openFindings }: {
  credential?: string;
  openFindings: (kind: FindingKind) => void;
}) {
  const [summary, setSummary] = useState<WorkspaceSummary>();
  const [failure, setFailure] = useState("");
  const [expandedJob, setExpandedJob] = useState<string>();
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void workspaceRequest<WorkspaceSummary>("workspace-summary", credential, controller.signal).then(
      (response) => { if (!controller.signal.aborted) setSummary(response); },
      (error: unknown) => { if (!controller.signal.aborted) setFailure(errorMessage(error)); },
    );
    return () => controller.abort();
  }, [credential, revision]);

  if (failure) return (
    <div>
      <p className="error" role="alert">{failure}</p>
      <button className="secondary" type="button" onClick={() => {
        setFailure("");
        setRevision(revision + 1);
      }}>Retry workspace summary</button>
    </div>
  );
  if (!summary) return <p role="status">Loading workspace summary…</p>;

  return (
    <div className="overview-summary">
      <section aria-label="Open findings">
        <ul className="overview-metrics">
          {findings.map(([kind, title, Icon]) => (
            <li key={kind}>
              <button type="button" onClick={() => openFindings(kind)}>
                <span>{title}</span>
                <Icon size={18} aria-hidden="true" />
                <strong>{summary.open_findings[kind]}</strong>
              </button>
            </li>
          ))}
        </ul>
      </section>
      <section className="overview-indexing" aria-labelledby="overview-indexing">
        <h2 id="overview-indexing">Recent indexing failures</h2>
        {!summary.failed_ingestions.length && <p className="indexing-healthy"><CircleCheck size={18} aria-hidden="true" />No recent indexing failures.</p>}
        {summary.failed_ingestions.map((job) => (
          <details key={job.id} open={expandedJob === job.id} onToggle={(event) => {
            const expanded = event.currentTarget.open;
            setExpandedJob((current) => expanded ? job.id : current === job.id ? undefined : current);
          }}>
            <summary>
              {job.failed_items} failed {job.failed_items === 1 ? "item" : "items"}
              {" · "}
              <time dateTime={job.updated_at}>{new Date(job.updated_at).toLocaleString()}</time>
            </summary>
            {expandedJob === job.id && <JobStatus id={job.id} kind="ingestion" credential={credential} />}
          </details>
        ))}
      </section>
    </div>
  );
}
