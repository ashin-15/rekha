"use client";

import { useCallback, useRef, useState } from "react";
import type { FormEvent } from "react";
import { CREDENTIAL_PATTERN, ID_PATTERN } from "../contract";
import type { JobAccepted } from "../contract";
import { useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { EvidenceDialog } from "./evidence-dialog";
import { Intake } from "./intake";
import { QueryDesk } from "./query-desk";
import type { CitationTarget } from "./evidence-dialog";

export function Workspace({ mode }: { mode: "mock" | "live" }) {
  const [credential, setCredential] = useState<string>();
  const credentialInput = useRef<HTMLInputElement>(null);
  const [citation, setCitation] = useState<CitationTarget>();
  const [issue, setIssue] = useState<string>();
  const [queryRevision, setQueryRevision] = useState(0);
  const [cleanupJob, setCleanupJob] = useState<string>();
  const { start: startDeletion, cancel: cancelDeletion } = useLatestRequest();
  const mock = mode === "mock";

  const clearResults = useCallback(() => {
    setCitation(undefined);
    setQueryRevision((revision) => revision + 1);
  }, []);

  async function deleteSource(documentId: string) {
    const signal = startDeletion();
    const result = await workspaceRequest<JobAccepted>(
      `documents/${encodeURIComponent(documentId)}`, credential, signal, "DELETE",
    );
    if (signal.aborted) return;
    if (typeof result.job_id !== "string" || !ID_PATTERN.test(result.job_id)) throw new WorkspaceError(503);
    clearResults();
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
      <header className="masthead">
        <div className="masthead-inner">
          <div className="brand"><span className="brand-mark" aria-hidden="true">A</span><span>Aignite</span></div>
          <div className="connection">
            <span className={`mode-label ${mock ? "mock" : ""}`}>{mock ? "Mock workspace" : "Live API"}</span>
            {!mock && credential && (
              <button className="disconnect" type="button" onClick={() => {
                cancelDeletion();
                clearResults();
                setCleanupJob(undefined);
                setCredential(undefined);
              }}>
                Disconnect
              </button>
            )}
          </div>
        </div>
      </header>
      <main className="shell">
        {mock && <p className="mock-banner">Synthetic mock results from OpenAPI 0.1.0. Uploads here simulate indexing.</p>}
        {mock || credential ? (
          <div className="workbench">
            <QueryDesk key={queryRevision} credential={credential} mock={mock} open={setCitation} />
            <Intake credential={credential} cleanupJob={cleanupJob} onIndexed={clearResults} />
          </div>
        ) : (
          <section className="connect-panel" aria-labelledby="connect-heading">
            <h1 id="connect-heading">Connect to your sources</h1>
            <p className="muted">Enter the session credential issued for the Aignite API.</p>
            <form method="post" onSubmit={connect} autoComplete="off">
              <label htmlFor="credential">API session credential</label>
              <input id="credential" ref={credentialInput} type="password" maxLength={4096} autoFocus />
              <button className="primary" type="submit">Connect</button>
              {issue && <p className="error" role="alert">{issue}</p>}
            </form>
          </section>
        )}
      </main>
      {citation && (
        <EvidenceDialog key={citation.id} {...citation} credential={credential} close={() => setCitation(undefined)}
          deleteSource={deleteSource} />
      )}
    </>
  );
}
