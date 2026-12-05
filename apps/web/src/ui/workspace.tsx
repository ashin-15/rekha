"use client";

import { FileStack, LayoutDashboard, MessageSquareText, Network, Workflow, PanelLeftClose, PanelLeftOpen, Plus, RefreshCw, Search, Settings, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { deskFromPath, deskPaths, type Desk } from "../desk-routing";
import { CREDENTIAL_PATTERN, ID_PATTERN } from "../contract";
import type { DocumentPage, IssueFilters, JobAccepted } from "../contract";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { AiSettingsPanel } from "./ai-settings";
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

const settingsDesk = { title: "Settings", description: "Manage AI for your workspace." };

const desks = [
  { id: "overview", label: "Overview", title: "Overview", description: "See workspace activity and the findings that need attention.", icon: LayoutDashboard },
  { id: "query", label: "Ask Rekha", title: "Ask Rekha", description: "Find answers and source passages with evidence you can inspect.", icon: MessageSquareText },
  { id: "graph", label: "Knowledge Graph", title: "Knowledge Graph", description: "Explore documented relationships between systems and their owners.", icon: Workflow },
  { id: "impact", label: "Impact Studio", title: "Impact Studio", description: "Trace what a proposed change could affect and inspect the evidence.", icon: Network },
  { id: "findings", label: "Knowledge Health", title: "Knowledge Health", description: "Review conflicts, stale information, and gaps in documented ownership.", icon: ShieldCheck },
  { id: "sources", label: "Knowledge Hub", title: "Knowledge Hub", description: "Manage the documents and integrations that inform your workspace.", icon: FileStack },
] as const;

type ClearRun =
  | { phase: "checking" }
  | { phase: "ready"; ids: string[] }
  | { phase: "clearing"; processed: number; total: number };

async function listImportedDocumentIds(credential: string | undefined, signal: AbortSignal) {
  const ids = new Set<string>();
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: "100" });
    if (cursor) query.set("cursor", cursor);
    const page: DocumentPage = await workspaceRequest(`documents?${query}`, credential,
      AbortSignal.any([signal, AbortSignal.timeout(35_000)]));
    for (const item of page.items) {
      if (!item.can_delete || item.origin === "webdav") continue;
      if (!ID_PATTERN.test(item.id)) throw new WorkspaceError(503);
      ids.add(item.id);
    }
    const next: string | null = page.next_cursor;
    if (next !== null && (!ID_PATTERN.test(next) || (cursor && next <= cursor))) throw new WorkspaceError(503);
    cursor = next;
  } while (cursor);
  return [...ids];
}

async function requestSourceDeletion(id: string, credential: string | undefined, signal: AbortSignal) {
  const result = await workspaceRequest<JobAccepted>(
    `documents/${encodeURIComponent(id)}`, credential, signal, "DELETE",
  );
  if (typeof result.job_id !== "string" || !ID_PATTERN.test(result.job_id)) throw new WorkspaceError(503);
  return result.job_id;
}

export function Workspace({ mode, accountEmail, demoCredentialLogin, initialDesk, canManageAi }: {
  mode: "mock" | "live";
  initialDesk: Desk;
  accountEmail?: string;
  demoCredentialLogin?: boolean;
  canManageAi?: boolean;
}) {
  const [desk, setDesk] = useState<Desk>(initialDesk);
  const [findingKind, setFindingKind] = useState<IssueFilters["kind"]>();
  const [replacement, setReplacement] = useState<ReplacementTarget>();
  const [importOpen, setImportOpen] = useState(false);
  const [importPending, setImportPending] = useState(false);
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
  const { start: startBulkRequest, cancel: cancelBulkRequest } = useLatestRequest();
  const clearDialog = useRef<HTMLDialogElement>(null);
  const [clearRun, setClearRun] = useState<ClearRun>();
  const [clearOutcome, setClearOutcome] = useState<{ summary?: string; error?: string }>();
  const clearing = clearRun?.phase === "clearing";
  const mock = mode === "mock";
  const activeDesk = desk === "settings" ? settingsDesk : desks.find(({ id }) => id === desk) ?? desks[0];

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
    const jobId = await requestSourceDeletion(documentId, credential, signal);
    if (signal.aborted) return;
    citationTrigger.current = null;
    setCitation(undefined);
    setResultRevision((revision) => revision + 1);
    setCleanupJob(jobId);
  }

  async function prepareClear() {
    const dialog = clearDialog.current;
    if (!dialog || dialog.open || inventoryPending || importPending) return;
    const signal = startBulkRequest();
    setClearOutcome(undefined);
    setClearRun({ phase: "checking" });
    dialog.showModal();
    try {
      const ids = await listImportedDocumentIds(credential, signal);
      if (signal.aborted || !dialog.open) return;
      if (ids.length) {
        setClearRun({ phase: "ready", ids });
      } else {
        setClearOutcome({ summary: "There are no imported documents available to clear." });
        setInventoryRevision((revision) => revision + 1);
        dialog.close();
        requestAnimationFrame(() => document.getElementById("inventory-heading")?.focus());
      }
    } catch (error) {
      if (signal.aborted || !dialog.open) return;
      setClearOutcome({ error: `Could not read the full document inventory. ${errorMessage(error)}` });
      dialog.close();
    }
  }

  async function clearImportedDocuments() {
    if (clearRun?.phase !== "ready" || importPending || !clearDialog.current?.open) return;
    const signal = startBulkRequest();
    const { ids } = clearRun;
    let accepted = 0;
    let processed = 0;
    let failure: string | undefined;
    setClearRun({ phase: "clearing", processed, total: ids.length });
    for (const id of ids) {
      try {
        await requestSourceDeletion(id, credential, AbortSignal.any([signal, AbortSignal.timeout(35_000)]));
        accepted += 1;
      } catch (error) {
        // A concurrent deletion can make a document unavailable after confirmation.
        if (!(error instanceof WorkspaceError) || error.status !== 404) {
          failure = errorMessage(error);
          break;
        }
      }
      if (signal.aborted) return;
      processed += 1;
      setClearRun({ phase: "clearing", processed, total: ids.length });
    }
    if (signal.aborted) return;
    const summary = `${accepted} of ${ids.length} ${ids.length === 1 ? "document" : "documents"} accepted for removal.`;
    const unavailable = processed - accepted;
    setClearOutcome({
      summary: `${summary}${unavailable ? ` ${unavailable} already unavailable.` : ""}${accepted ? " Cleanup continues in the background." : ""}`,
      error: failure && `Clearing stopped. ${failure} Review the refreshed inventory before trying again.`,
    });
    clearDialog.current?.close();
    clearResults();
    requestAnimationFrame(() => document.getElementById("inventory-heading")?.focus());
  }

  useEffect(() => {
    function restoreDesk() {
      const next = deskFromPath(window.location.pathname);
      if (!next || (next === "settings" && !canManageAi)) return;
      citationTrigger.current = null;
      setCitation(undefined);
      setFindingKind(undefined);
      setDesk(next);
    }
    window.addEventListener("popstate", restoreDesk);
    return () => window.removeEventListener("popstate", restoreDesk);
  }, [canManageAi]);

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
                cancelBulkRequest();
                clearResults();
                setCleanupJob(undefined);
                setClearOutcome(undefined);
                setImportPending(false);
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
            {canManageAi && <button type="button" aria-label="Settings" title={collapsed ? "Settings" : undefined}
              aria-current={desk === "settings" ? "page" : undefined} onClick={() => navigate("settings")}>
              <Settings aria-hidden="true" /><span>Settings</span>
            </button>}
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
                  <button type="button" className="primary hub-import-button" disabled={Boolean(clearRun)} onClick={() => {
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
                {clearOutcome?.summary && <p className="inventory-clear-feedback" role="status">{clearOutcome.summary}</p>}
                {clearOutcome?.error && <p className="inventory-clear-feedback error" role="alert">{clearOutcome.error}</p>}
                {desk === "sources" && (
                  <DocumentInventory key={`${resultRevision}-${inventoryRevision}`} credential={credential} remove={deleteSource}
                    clearImported={mock ? undefined : prepareClear} clearDisabled={importPending}
                    onPendingChange={setInventoryPending} live={!mock} openCitation={openCitation}
                    replace={(target) => {
                      if (clearRun) return;
                      setReplacement(target);
                      setImportOpen(true);
                    }} />
                )}
                {desk === "sources" && !mock && <WebDAVSettings credential={credential} onSynced={clearResults} />}
                <Intake credential={credential} onIndexed={mock ? undefined : clearResults} onPendingChange={setImportPending} replacement={replacement}
                  open={importOpen && !clearRun && desk === "sources"} onClose={() => setImportOpen(false)}
                  cancelReplacement={() => setReplacement(undefined)} />
              </div>
              {desk === "settings" && canManageAi && <AiSettingsPanel />}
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
      <dialog ref={clearDialog} className="inventory-delete-dialog inventory-clear-dialog"
        aria-labelledby="inventory-clear-heading" aria-describedby="inventory-clear-description"
        closedby={clearing ? "none" : "closerequest"}
        onCancel={(event) => { if (clearing) event.preventDefault(); }}
        onClose={() => { cancelBulkRequest(); setClearRun(undefined); }}>
        <h1 id="inventory-clear-heading">Clear imported documents?</h1>
        <p id="inventory-clear-description">This removes all versions of these imported documents from workspace results for everyone who can access them.</p>
        {clearRun?.phase === "checking" && <p role="status">Checking imported documents…</p>}
        {clearRun?.phase === "ready" && <p role="status">{clearRun.ids.length} {clearRun.ids.length === 1 ? "document" : "documents"} will be removed.</p>}
        {clearRun?.phase === "clearing" && <p role="status">Clearing documents… {clearRun.processed} of {clearRun.total} processed.</p>}
        <div className="inventory-dialog-actions">
          <form method="dialog"><button className="secondary" type="submit" disabled={clearing} autoFocus>Cancel</button></form>
          <button className="inventory-confirm-delete" type="button" disabled={clearRun?.phase !== "ready"}
            onClick={() => void clearImportedDocuments()}>Clear documents</button>
        </div>
      </dialog>
      {citation && (
        <EvidenceDialog key={citation.id} {...citation} credential={credential} close={closeCitation}
          deleteSource={deleteSource} />
      )}
    </>
  );
}
