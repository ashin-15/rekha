"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import type { AiKeyInput, AiSettings } from "../contract";
import { errorMessage, useLatestRequest, WorkspaceError, workspaceRequest } from "./api";
import { AiStatusPanel } from "./ai-status";

const endpoint = "ai/settings";
const healthLabel = {
  untested: "Needs testing",
  healthy: "Ready",
  invalid: "Key rejected",
  temporarily_unavailable: "Test unavailable",
} satisfies Record<AiSettings["keys"][number]["health"], string>;

export function AiSettingsPanel() {
  const [settings, setSettings] = useState<AiSettings>();
  const [busy, setBusy] = useState("Loading AI settings…");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revision, setRevision] = useState(0);
  const { start } = useLatestRequest();

  useEffect(() => {
    const controller = new AbortController();
    void workspaceRequest<AiSettings>(endpoint, undefined, controller.signal).then(
      (result) => { if (!controller.signal.aborted) setSettings(result); },
      (failure: unknown) => { if (!controller.signal.aborted) setError(errorMessage(failure)); },
    ).finally(() => { if (!controller.signal.aborted) setBusy(""); });
    return () => controller.abort();
  }, [revision]);

  async function update(path: string, submission: Record<string, unknown> | "DELETE", pending: string, success?: string) {
    if (busy) return false;
    const signal = start();
    setBusy(pending);
    setNotice("");
    setError("");
    try {
      const result = await workspaceRequest<AiSettings>(path, undefined, signal, submission);
      if (signal.aborted) return false;
      setSettings(result);
      if (success) setNotice(success);
      return true;
    } catch (failure) {
      if (!signal.aborted) {
        const conflict = path === "ai/keys" ? "This key is already saved or the pool has eight keys." : "Test a key successfully before enabling Gemini.";
        setError(failure instanceof WorkspaceError && failure.status === 409 ? conflict : errorMessage(failure));
      }
      return false;
    } finally {
      if (!signal.aborted) setBusy("");
    }
  }

  async function addKey(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    const submission: AiKeyInput = {
      label: String(fields.get("label") ?? "").trim(),
      project_number: String(fields.get("project_number") ?? "").trim(),
      key: String(fields.get("key") ?? "").trim(),
      paid_confirmed: true,
    };
    const input = form.elements.namedItem("key");
    if (input instanceof HTMLInputElement) input.value = "";
    if (await update("ai/keys", submission, "Saving key…", "Key saved. Test it before use.")) form.reset();
  }

  const canEnable = settings?.keys.some((key) => key.health === "healthy");
  return (
    <section className="webdav-settings ai-settings" aria-labelledby="ai-heading">
      <h2 id="ai-heading">AI</h2>
      <AiStatusPanel key={`${settings?.enabled}-${settings?.groq_available}-${settings?.gemini_deployment_available}`} live detailed />
      <div role="status">{busy || notice}</div>
      {error && <p className="error" role="alert">{error}</p>}
      {!settings && !busy && <Button variant="outline" onClick={() => {
        setBusy("Loading AI settings…");
        setError("");
        setRevision((value) => value + 1);
      }}>Retry</Button>}
      {settings && <>
        {settings.groq_available && <p>Groq is on for this deployment. When you ask a question or summarize a document, Rekha sends the question and authorized excerpts needed for that request to Groq.</p>}
        {settings.gemini_deployment_available && <p>Paid Gemini is available through the deployment. It can select evidence when Groq is unavailable.</p>}
        <p className="muted">When workspace Gemini keys are enabled, Rekha sends Ask Rekha questions and authorized source excerpts to Google for answers and document highlights. Google may temporarily log prompts and responses on paid Gemini projects.</p>
        <div className="webdav-actions">
          <strong>{settings.enabled && settings.available ? "Gemini enabled" : "Gemini off"}</strong>
          <Button type="button" variant={settings.enabled ? "outline" : "default"}
            disabled={Boolean(busy) || (!settings.enabled && (!settings.available || !canEnable))}
            onClick={() => void update(endpoint, { enabled: !settings.enabled }, "Updating Gemini…")}>
            {settings.enabled ? "Turn off Gemini" : "Enable Gemini and share excerpts"}
          </Button>
        </div>
        {!settings.available && <p className="muted">Gemini is unavailable on this deployment. You can still remove saved keys.</p>}
        <h3>Gemini keys</h3>
        <p className="muted">Test each key before using it. Keys in the same Google Cloud project share that project’s quota.</p>
        {settings.keys.length > 0 && <ul className="webdav-runs ai-keys">
          {settings.keys.map((key) => (
            <li key={key.id}>
              <div><strong>{key.label}</strong><div className="muted">Project {key.project_number} · {healthLabel[key.health]}</div></div>
              <div className="webdav-actions">
                <Button variant="outline" type="button" aria-label={`Test ${key.label}`}
                  disabled={Boolean(busy) || !settings.available}
                  onClick={() => void update(`ai/keys/${key.id}/test`, {}, `Testing ${key.label}…`)}>Test</Button>
                <Button variant="outline" type="button" aria-label={`Remove ${key.label}`}
                  disabled={Boolean(busy)}
                  onClick={() => void update(`ai/keys/${key.id}`, "DELETE", "Removing key…", "Key removed.")}>Remove</Button>
              </div>
            </li>
          ))}
        </ul>}
        {settings.available && settings.keys.length < 8 && <form className="webdav-form" method="post" autoComplete="off" onSubmit={addKey}>
          <label htmlFor="gemini-label">Key label</label>
          <input id="gemini-label" name="label" required maxLength={80} />
          <label htmlFor="gemini-project">Google Cloud project number</label>
          <input id="gemini-project" name="project_number" type="text" inputMode="numeric" pattern="[1-9][0-9]{0,19}" maxLength={20} required />
          <label htmlFor="gemini-key">Gemini API key</label>
          <input id="gemini-key" name="key" type="password" autoComplete="off" spellCheck={false} autoCapitalize="none"
            aria-describedby="gemini-key-hint" pattern={"AQ\\.[A-Za-z0-9._\\-]+"} maxLength={2048} required />
          <p className="muted" id="gemini-key-hint">Enter an authorization key beginning with AQ.</p>
          <label className="ai-consent"><input type="checkbox" name="paid_confirmed" required /> I confirmed this key belongs to an actively billed Google Cloud project.</label>
          <div><Button type="submit" disabled={Boolean(busy)}>Add key</Button></div>
        </form>}
      </>}
    </section>
  );
}
