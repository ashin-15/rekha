"use client";

import { Button } from "@/components/ui/button";

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { WebDAVConfiguration, WebDAVConnector, WebDAVRun } from "../contract";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";

const endpoint = "connectors/webdav";
const labels = { queued: "Queued", succeeded: "Succeeded", failed: "Failed" };

function Credentials({ prefix, label }: { prefix: string; label: string }) {
  return (
    <fieldset>
      <legend>{label}</legend>
      <label htmlFor={`${prefix}-user`}>Username</label>
      <input id={`${prefix}-user`} name={`${prefix}-user`} type="text" autoComplete="off" maxLength={256} required />
      <label htmlFor={`${prefix}-password`}>Password</label>
      <input id={`${prefix}-password`} name={`${prefix}-password`} type="password" autoComplete="new-password" maxLength={512} required />
    </fieldset>
  );
}

export function WebDAVSettings({ credential, onSynced }: {
  credential?: string;
  onSynced: () => void;
}) {
  const [connector, setConnector] = useState<WebDAVConnector>();
  const [failure, setFailure] = useState("");
  const [denied, setDenied] = useState(false);
  const [pending, setPending] = useState(false);
  const [editing, setEditing] = useState(false);
  const [revision, setRevision] = useState(0);
  const syncId = useRef<string>(undefined);
  const { start } = useLatestRequest();
  const queued = connector?.runs.some((run) => run.status === "queued") ?? false;

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const next = await workspaceRequest<WebDAVConnector>(endpoint, credential, controller.signal);
        if (controller.signal.aborted) return;
        setConnector(next);
        const active = next.runs.find((run) => run.operation === "sync" && run.status === "queued");
        if (active) syncId.current = active.id;
        if (syncId.current && next.runs.some((run) => run.id === syncId.current && run.status !== "queued")) {
          syncId.current = undefined;
          onSynced();
        }
        if (next.runs.some((run) => run.status === "queued")) timer = setTimeout(refresh, 1500);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof WorkspaceError && error.status === 403) setDenied(true);
        else setFailure(errorMessage(error));
      }
    }
    void refresh();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [credential, onSynced, revision]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const credentials = (prefix: string) => ({
      user: String(data.get(`${prefix}-user`) ?? ""),
      password: String(data.get(`${prefix}-password`) ?? ""),
    });
    const configuration: WebDAVConfiguration = {
      collection: String(data.get("collection") ?? "").trim(),
      inventory: credentials("inventory"),
      reader: credentials("reader"),
      ...(connector?.requires_support_reader ? { support_reader: credentials("support") } : {}),
    };
    await submit(async (signal) => {
      const next = await workspaceRequest<WebDAVConnector>(endpoint, credential, signal, configuration);
      if (signal.aborted) return;
      form.reset();
      setConnector(next);
      setEditing(false);
      onSynced();
    });
  }

  async function submit(operation: (signal: AbortSignal) => Promise<void>) {
    if (pending) return;
    const signal = start();
    setPending(true);
    setFailure("");
    try {
      await operation(signal);
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  function queue(operation: WebDAVRun["operation"]) {
    void submit(async (signal) => {
      const run = await workspaceRequest<WebDAVRun>(`${endpoint}/runs`, credential, signal, { operation });
      if (signal.aborted) return;
      if (operation === "sync") syncId.current = run.id;
      setConnector((current) => current && { ...current, runs: [run, ...current.runs].slice(0, 10) });
      setRevision((value) => value + 1);
    });
  }

  if (denied) return null;
  return (
    <section className="webdav-settings" aria-labelledby="webdav-heading">
      <h2 id="webdav-heading">WebDAV integration</h2>
      {!connector && !failure && <p role="status">Loading integration…</p>}
      {failure && <p className="error" role="alert">{failure}</p>}
      {connector && !connector.available && <p className="muted">WebDAV administration is disabled on this deployment.</p>}
      {connector?.collection && <p className="webdav-url">{connector.collection}</p>}
      {connector?.available && (
        <div className="webdav-actions">
          <Button variant="outline" size="lg" type="button" disabled={pending || queued}
            aria-expanded={editing} onClick={() => setEditing(!editing)}>
            {editing ? "Close configuration" : "Configure WebDAV"}
          </Button>
          {connector.collection && <>
            <Button variant="outline" size="lg" type="button" disabled={pending || queued} onClick={() => queue("test")}>Test connection</Button>
            <Button size="lg" type="button" disabled={pending || queued} onClick={() => queue("sync")}>Sync now</Button>
          </>}
        </div>
      )}
      {editing && <form className="webdav-form" onSubmit={save}>
        <label htmlFor="webdav-collection">Collection URL</label>
        <input id="webdav-collection" type="url" name="collection" defaultValue={connector?.collection ?? ""} maxLength={1024} required />
        <div className="webdav-accounts">
          <Credentials prefix="inventory" label="Inventory account" />
          <Credentials prefix="reader" label={connector?.requires_support_reader ? "Engineering reader" : "Reader account"} />
          {connector?.requires_support_reader && <Credentials prefix="support" label="Support reader" />}
        </div>
        <Button size="lg" type="submit" disabled={pending || queued}>Save configuration</Button>
      </form>}
      {!!connector?.runs.length && <section aria-label="Recent WebDAV runs">
        <ul className="webdav-runs">
          {connector.runs.map((run) => (
            <li key={run.id}>
              <span>{run.operation === "test" ? "Connection test" : "Collection sync"}</span>
              <strong>{labels[run.status]}</strong>
              <time dateTime={run.finished_at ?? run.created_at}>
                {new Date(run.finished_at ?? run.created_at).toLocaleString()}
              </time>
            </li>
          ))}
        </ul>
      </section>}
      {failure && <button className="brief-link" type="button" onClick={() => {
        setFailure("");
        setRevision((value) => value + 1);
      }}>Refresh integration status</button>}
    </section>
  );
}
