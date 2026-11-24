"use client";

import { useCallback, useRef, useState } from "react";
import type { FormEvent } from "react";
import { CREDENTIAL_PATTERN, ID_PATTERN } from "../contract";
import type { JobAccepted } from "../contract";
import { useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { AccountSignOut } from "./account-controls";
import { EvidenceDialog } from "./evidence-dialog";
import { FindingsDesk } from "./findings-desk";
import { ImpactDesk } from "./impact-desk";
import { Intake, JobStatus } from "./intake";
import { QueryDesk } from "./query-desk";
import { RekhaMark } from "./rekha-mark";
import { ThemeSwitch } from "./theme-switch";
import type { CitationTarget } from "./evidence-dialog";

const desks = [
  { id: "query", label: "Query", title: "Explore your sources", description: "Search source records or ask a question backed by exact passages.", icon: "M11 11l4 4M12 7.5a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0Z" },
  { id: "sources", label: "Sources", title: "Sources", description: "Import documents and track their indexing status.", icon: "M3 3h9l3 3v9H3zM11 3v4h4M6 10h6M6 12.5h4" },
  { id: "impact", label: "Trace impact", title: "Trace change impact", description: "Follow documented dependencies and find who owns the affected systems.", icon: "M6 9h3m0 0V4h3M9 9v5h3M2 7h4v4H2zM12 2h4v4h-4zM12 12h4v4h-4z" },
  { id: "findings", label: "Findings", title: "Findings", description: "Compare source evidence and record a review decision.", icon: "M4 2h8l2 2v12H4zM7 6h4M7 9h4M7 12h3" },
] as const;

export function Workspace({ mode, accountEmail, accessPending, demoCredentialLogin }: {
  mode: "mock" | "live";
  accountEmail?: string;
  accessPending?: boolean;
  demoCredentialLogin?: boolean;
}) {
  const [desk, setDesk] = useState<(typeof desks)[number]["id"]>("query");
  const [credential, setCredential] = useState<string>();
  const credentialInput = useRef<HTMLInputElement>(null);
  const deskHeading = useRef<HTMLHeadingElement>(null);
  const citationTrigger = useRef<HTMLElement>(null);
  const [citation, setCitation] = useState<CitationTarget>();
  const [issue, setIssue] = useState<string>();
  const [resultRevision, setResultRevision] = useState(0);
  const [cleanupJob, setCleanupJob] = useState<string>();
  const { start: startDeletion, cancel: cancelDeletion } = useLatestRequest();
  const mock = mode === "mock";
  const activeDesk = desks.find(({ id }) => id === desk) ?? desks[0];

  const openCitation = useCallback((target: CitationTarget, trigger: HTMLButtonElement) => {
    citationTrigger.current = trigger;
    setCitation(target);
  }, []);

  const closeCitation = useCallback(() => {
    const trigger = citationTrigger.current;
    citationTrigger.current = null;
    setCitation(undefined);
    requestAnimationFrame(() => {
      if (trigger?.isConnected) trigger.focus();
      else deskHeading.current?.focus();
    });
  }, []);

  const clearResults = useCallback(() => {
    if (citationTrigger.current) {
      closeCitation();
    }
    setResultRevision((revision) => revision + 1);
  }, [closeCitation]);

  async function deleteSource(documentId: string) {
    const signal = startDeletion();
    const result = await workspaceRequest<JobAccepted>(
      `documents/${encodeURIComponent(documentId)}`, credential, signal, "DELETE",
    );
    if (signal.aborted) return;
    if (typeof result.job_id !== "string" || !ID_PATTERN.test(result.job_id)) throw new WorkspaceError(503);
    citationTrigger.current = null;
    setCitation(undefined);
    setResultRevision((revision) => revision + 1);
    setCleanupJob(result.job_id);
  }

  function connect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const token = credentialInput.current?.value.trim() ?? "";
    if (!CREDENTIAL_PATTERN.test(token)) {
      setIssue("Enter an API session credential without spaces.");
      return;
    }
    setIssue(undefined);
    setCredential(token);
    form.reset();
  }

  return (
    <>
      <a className="skip-link" href="#workspace-content">Skip to work area</a>
      <header className="masthead">
        <div className="masthead-inner">
          <div className="brand">
            <RekhaMark />
            <span>Rekha</span><span className="brand-malayalam" lang="ml">രേഖ</span>
          </div>
          <div className="connection">
            <span className={`mode-label ${mock ? "mock" : ""}`}><span>{mock ? "Mock workspace" : "Live API"}</span></span>
            {!mock && credential && (
              <button className="disconnect" type="button" onClick={() => {
                cancelDeletion();
                clearResults();
                setCleanupJob(undefined);
                setCredential(undefined);
                setDesk("query");
              }}>
                Disconnect
              </button>
            )}
            {accountEmail && <AccountSignOut email={accountEmail} />}
            <ThemeSwitch />
          </div>
        </div>
      </header>
      {accessPending ? (
        <main id="workspace-content" className="shell" tabIndex={-1}>
          <header className="desk-header">
            <h1>Request workspace access</h1>
            <p>Your account is ready. Ask your workspace administrator to assign source access.</p>
          </header>
        </main>
      ) : !demoCredentialLogin || credential ? (
        <div className="workbench" data-desk={desk}>
          <nav className="desk-nav" aria-label="Workbench desks">
            {desks.map(({ id, label, icon }) => (
              <button key={id} type="button" aria-current={desk === id ? "page" : undefined}
                onClick={() => setDesk(id)}>
                <svg viewBox="0 0 18 18" aria-hidden="true"><path d={icon} /></svg>
                {label}
              </button>
            ))}
          </nav>
          <main id="workspace-content" className="shell" tabIndex={-1}>
            <div className="desk-content">
              {mock && <p className="mock-banner">Synthetic mock results from OpenAPI 0.1.0. Uploads here simulate indexing.</p>}
              <header className="desk-header">
                <h1 ref={deskHeading} tabIndex={-1}>{activeDesk.title}</h1>
                <p>{activeDesk.description}</p>
              </header>
              {cleanupJob && <JobStatus key={cleanupJob} id={cleanupJob} credential={credential} />}
              <div className="desk-panel" hidden={desk !== "query"}>
                <QueryDesk key={resultRevision} credential={credential} open={openCitation} />
              </div>
              <div className="desk-panel" hidden={desk !== "sources"}>
                <Intake credential={credential} onIndexed={clearResults} />
              </div>
              {desk === "impact" && <div className="desk-panel impact-panel">
                <ImpactDesk key={resultRevision} credential={credential} mock={mock} open={openCitation} />
              </div>}
              {desk === "findings" && <div className="desk-panel">
                <FindingsDesk key={resultRevision} credential={credential} open={openCitation} />
              </div>}
            </div>
          </main>
        </div>
      ) : (
        <main id="workspace-content" className="shell connection-shell" tabIndex={-1}>
          <div className="connect-intro">
            <h1>Trace the impact<br />before you change it.</h1>
            <p>Follow documented dependencies and open the evidence behind each finding.</p>
          </div>
          <section className="connect-panel" aria-labelledby="connect-heading">
            <h2 id="connect-heading">Connect to your sources</h2>
            <p className="muted">Enter the API session credential issued for your workspace.</p>
            <form method="post" onSubmit={connect} autoComplete="off">
              <label htmlFor="credential">API session credential</label>
              <input id="credential" ref={credentialInput} type="password" maxLength={4096} autoFocus />
              <button className="primary" type="submit">Connect</button>
              {issue && <p className="error" role="alert">{issue}</p>}
            </form>
          </section>
        </main>
      )}
      {citation && (
        <EvidenceDialog key={citation.id} {...citation} credential={credential} close={closeCitation}
          deleteSource={deleteSource} />
      )}
    </>
  );
}
