"use client";

import { FileStack, LayoutDashboard, MessageSquareText, Network, Workflow, PanelLeftClose, PanelLeftOpen, Plus, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { deskFromPath, deskPaths, type Desk } from "../desk-routing";
import { CREDENTIAL_PATTERN, ID_PATTERN } from "../contract";
import type { IssueFilters, JobAccepted } from "../contract";
import { useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { AccountSignOut } from "./account-controls";
import { DocumentInventory } from "./document-inventory";
import { EvidenceDialog } from "./evidence-dialog";
import { FindingsDesk } from "./findings-desk";
import { ImpactDesk } from "./impact-desk";
import { Hint } from "./hint";
import { KnowledgeGraph } from "./knowledge-graph";
import { Intake, JobStatus } from "./intake";
import type { ReplacementTarget } from "./intake";
import { OverviewSummary } from "./overview-summary";
import { QueryDesk } from "./query-desk";
import { RekhaMark } from "./rekha-mark";
import { WebDAVSettings } from "./webdav-settings";
import { ThemeSwitch } from "./theme-switch";
import type { CitationTarget } from "./evidence-dialog";

const overviewActions = {
  overview: "Overview",
  query: "Ask a question",
  graph: "Explore graph",
  impact: "Trace a change",
  findings: "Review findings",
  sources: "Import documents",
};

const desks = [
  { id: "overview", label: "Overview", title: "Overview", description: "See workspace activity and the findings that need attention.", icon: LayoutDashboard },
  { id: "query", label: "Ask Rekha", title: "Ask Rekha", description: "Find answers and source passages with evidence you can inspect.", icon: MessageSquareText },
  { id: "graph", label: "Knowledge Graph", title: "Knowledge Graph", description: "Explore documented relationships between systems and their owners.", icon: Workflow },
  { id: "impact", label: "Impact Studio", title: "Impact Studio", description: "Trace what a proposed change could affect and inspect the evidence.", icon: Network },
  { id: "findings", label: "Knowledge Health", title: "Knowledge Health", description: "Review conflicts, stale information, and gaps in documented ownership.", icon: ShieldCheck },
  { id: "sources", label: "Knowledge Hub", title: "Knowledge Hub", description: "Manage the documents and integrations that inform your workspace.", icon: FileStack },
] as const;

export function Workspace({ mode, accountEmail, demoCredentialLogin, initialDesk }: {
  mode: "mock" | "live";
  initialDesk: Desk;
  accountEmail?: string;
  demoCredentialLogin?: boolean;
}) {
  const [desk, setDesk] = useState<Desk>(initialDesk);
  const [findingKind, setFindingKind] = useState<IssueFilters["kind"]>();
  const [replacement, setReplacement] = useState<ReplacementTarget>();
  const [importOpen, setImportOpen] = useState(false);
  const [inventoryRevision, setInventoryRevision] = useState(0);
  const [inventoryPending, setInventoryPending] = useState(true);
  const [collapsed, setCollapsed] = useState(false);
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

  useEffect(() => {
    function restoreDesk() {
      const next = deskFromPath(window.location.pathname);
      if (!next) return;
      citationTrigger.current = null;
      setCitation(undefined);
      setFindingKind(undefined);
      setDesk(next);
    }
    window.addEventListener("popstate", restoreDesk);
    return () => window.removeEventListener("popstate", restoreDesk);
  }, []);

  function navigate(next: Desk, replace = false) {
    if (next !== desk) {
      citationTrigger.current = null;
      setCitation(undefined);
      const path = deskPaths[next];
      if (replace) window.history.replaceState(null, "", path);
      else window.history.pushState(null, "", path);
      setDesk(next);
    }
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
      <div className="workspace-frame" data-desk={desk} data-connected={!demoCredentialLogin || Boolean(credential)} data-collapsed={collapsed}>
      <header className="masthead">
        <div className="masthead-inner">
          <div className="brand">
            <RekhaMark />
            <span>Rekha</span><span className="brand-malayalam" lang="ml">രേഖ</span>
          </div>
          <div className="connection">
            {(!demoCredentialLogin || credential) && (
              <button type="button" className="workspace-search inline-flex items-center gap-2" onClick={() => {
                navigate("query");
                requestAnimationFrame(() => {
                  const tab = document.getElementById("query-tab-search");
                  tab?.click();
                  requestAnimationFrame(() => document.getElementById("query")?.focus());
                });
              }}><Search size={16} aria-hidden="true" /> Global search</button>
            )}
            <span className={`mode-label ${mock ? "mock" : ""}`}><span>{mock ? "Mock workspace" : "Live API"}</span></span>
            {!mock && credential && (
              <button className="disconnect" type="button" onClick={() => {
                cancelDeletion();
                clearResults();
                setCleanupJob(undefined);
                setReplacement(undefined);
                setCredential(undefined);
                navigate("overview", true);
              }}>
                Disconnect
              </button>
            )}
            {accountEmail && <AccountSignOut email={accountEmail} />}
            <ThemeSwitch />
          </div>
        </div>
      </header>
      {!demoCredentialLogin || credential ? (
        <div className="workbench" data-desk={desk} data-collapsed={collapsed}>
          <nav className="desk-nav" aria-label="Workbench desks">
            <div className="sidebar-header">
              <div className="brand sidebar-brand" aria-label="Rekha">
                <RekhaMark /><span>Rekha</span><span className="brand-malayalam" lang="ml">രേഖ</span>
              </div>
            <button className="sidebar-toggle" type="button" aria-expanded={!collapsed}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              onClick={() => setCollapsed(!collapsed)}>
              {collapsed ? <PanelLeftOpen aria-hidden="true" /> : <PanelLeftClose aria-hidden="true" />}
            </button>
            </div>
            {desks.map(({ id, label, icon: Icon }) => (
              <button key={id} type="button" aria-label={label} title={collapsed ? label : undefined}
                aria-current={desk === id ? "page" : undefined} onClick={() => { setFindingKind(undefined); navigate(id); }}>
                <Icon aria-hidden="true" />
                <span>{label}</span>
              </button>
            ))}
          </nav>
          <main id="workspace-content" className="shell" tabIndex={-1}>
            <div className="desk-content">
              {mock && <p className="mock-banner">Synthetic mock results from OpenAPI 0.1.0. Uploads here simulate indexing.</p>}
              <header className="desk-header">
                <div className="desk-heading">
                  <h1 ref={deskHeading} tabIndex={-1}>{activeDesk.title}</h1>
                  <p>{activeDesk.description}</p>
                </div>
                {desk === "sources" && <div className="desk-header-actions hub-header-actions">
                  <Hint content="Refresh documents" describe={false}><button type="button" className="hub-icon-button hub-refresh-button"
                    aria-label="Refresh documents" disabled={inventoryPending} onClick={() => {
                      setInventoryPending(true);
                      setInventoryRevision((value) => value + 1);
                    }}><RefreshCw size={16} aria-hidden="true" /></button></Hint>
                  <button type="button" className="primary hub-import-button" onClick={() => {
                  setReplacement(undefined);
                  setImportOpen(true);
                }}><Plus size={16} aria-hidden="true" />Import Source</button></div>}
              </header>
              {desk === "overview" && <>
                <OverviewSummary key={resultRevision} credential={credential} openFindings={(kind) => {
                  setFindingKind(kind);
                  navigate("findings");
                  requestAnimationFrame(() => deskHeading.current?.focus());
                }} />
                <section className="overview-quick-actions" aria-labelledby="quick-actions-heading">
                  <h2 id="quick-actions-heading">Quick actions</h2>
                  <div className="overview-actions">
                  {desks.filter(({ id }) => id !== "overview").map(({ id, icon: Icon }) => (
                    <button key={id} type="button" onClick={() => { setFindingKind(undefined); navigate(id); }}>
                      <Icon size={18} aria-hidden="true" /><span>{overviewActions[id]}</span>
                    </button>
                  ))}
                  </div>
                </section>
              </>}
              {cleanupJob && <JobStatus key={cleanupJob} id={cleanupJob} credential={credential} />}
              <div className="desk-panel" hidden={desk !== "query"}>
                <QueryDesk key={resultRevision} live={!mock} active={desk === "query"} credential={credential} open={openCitation} />
              </div>
              <div className="desk-panel sources-panel" hidden={desk !== "sources"}>
                {desk === "sources" && (
                  <DocumentInventory key={`${resultRevision}-${inventoryRevision}`} credential={credential} remove={deleteSource}
                    onPendingChange={setInventoryPending}
                    replace={(target) => {
                      setReplacement(target);
                      setImportOpen(true);
                    }} />
                )}
                {desk === "sources" && !mock && <WebDAVSettings credential={credential} onSynced={clearResults} />}
                <Intake credential={credential} onIndexed={mock ? undefined : clearResults} replacement={replacement}
                  open={importOpen && desk === "sources"} onClose={() => setImportOpen(false)}
                  cancelReplacement={() => setReplacement(undefined)} />
              </div>
              {desk === "graph" && <div className="desk-panel graph-panel">
                <KnowledgeGraph key={resultRevision} credential={credential} open={openCitation} />
              </div>}
              {desk === "impact" && <div className="desk-panel impact-panel">
                <ImpactDesk key={resultRevision} credential={credential} mock={mock} open={openCitation} />
              </div>}
              {desk === "findings" && <div className="desk-panel">
                <FindingsDesk key={`${resultRevision}-${findingKind ?? "all"}`} initialKind={findingKind} credential={credential} open={openCitation} />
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
      </div>
      {citation && (
        <EvidenceDialog key={citation.id} {...citation} credential={credential} close={closeCitation}
          deleteSource={deleteSource} />
      )}
    </>
  );
}
