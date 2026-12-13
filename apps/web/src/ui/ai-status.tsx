"use client";

import { useEffect, useState } from "react";
import type { AiStatus } from "../contract";
import { workspaceRequest } from "./api";

const routes: Record<AiStatus["answer_route"], string> = {
  groq: "Groq is configured for answers.",
  gemini: "Gemini is configured for answers.",
  ollama: "A local Ollama model is configured for answers.",
  experimental_groq: "Experimental Groq is configured for answers.",
  rule_based: "Answers use rule-based source extraction; no answering model is configured.",
  unavailable: "The configured answer model is unavailable or misconfigured.",
};
const semantic: Record<AiStatus["semantic_search"], string> = {
  ready: "Local semantic search is ready; existing documents may still need indexing.",
  not_configured: "Semantic search is not configured; search uses text matching.",
  unavailable: "Semantic search is unavailable; search uses text matching.",
};

export function AiStatusPanel({ credential, live, detailed = false }: {
  credential?: string; live: boolean; detailed?: boolean;
}) {
  const [status, setStatus] = useState<AiStatus>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!live) return;
    const controller = new AbortController();
    setFailed(false);
    setStatus(undefined);
    void workspaceRequest<AiStatus>("ai/status", credential, controller.signal).then(
      (value) => setStatus(value),
      () => { if (!controller.signal.aborted) setFailed(true); },
    );
    return () => controller.abort();
  }, [credential, live]);

  return <section className="ai-status" aria-label="Answer and search status">
    {!live ? <p className="muted">Mock workspace: answers and search use simulated results.</p>
      : failed ? <p className="muted">Answer and search status is unavailable.</p>
        : status ? <><p className="muted">{routes[status.answer_route] ?? "Answer configuration is unknown."}</p>
          <p className="muted">{semantic[status.semantic_search] ?? "Search readiness is unknown."}</p>
          <p className="muted">The configured provider may be unavailable when a question is asked.</p></>
          : <p className="muted">Checking answer and search status…</p>}
    {(detailed || (live && status?.answer_route === "rule_based")) && <details>
      <summary>Set up local AI and semantic search</summary>
      <p>These settings are managed on the server. If you use a hosted workspace, ask your deployment operator to configure them.</p>
      <p>Semantic search uses a local embedding model to find related passages. Install the optional semantic dependencies and pgvector, provision the model, set <code>AIGNITE_EMBEDDING_MODEL_PATH</code> and <code>AIGNITE_SEMANTIC_ENABLED=true</code> for the API and worker, run migrations and backfill, then restart both processes.</p>
      <p>Local model answering is experimental. Run Ollama on the API host, provision a model, and configure <code>AIGNITE_EXPERIMENT_ANSWER_MODE=retrieval-only</code>, <code>AIGNITE_EXPERIMENT_MODEL_PROVIDER=ollama</code>, <code>AIGNITE_EXPERIMENT_OLLAMA_MODEL</code>, and optionally <code>AIGNITE_EXPERIMENT_OLLAMA_PORT</code>. Restart the API. Cloud providers take priority; personal workspace owners do not use the experimental route.</p>
      <p>Operators: follow the <a href="https://github.com/ashin-15/rekha/blob/main/docs/backend/vector-search.md">semantic search setup guide</a> and <a href="https://github.com/ashin-15/rekha/blob/main/docs/backend/p10-model-comparison.md">local model setup guide</a>, then return here to check status. No cloud API key is needed for these local models.</p>
    </details>}
  </section>;
}
