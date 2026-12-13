"use client";

import { useEffect, useState } from "react";
import type { AiStatus } from "../contract";
import { workspaceRequest } from "./api";

const routes: Record<AiStatus["answer_route"], string> = {
  groq: "Cloud AI (Groq) is set up",
  gemini: "Cloud AI (Gemini) is set up",
  ollama: "Local AI (Ollama) is set up",
  experimental_groq: "Cloud AI (Groq) is set up for testing",
  rule_based: "Uses rules to find information in your sources; AI is off",
  unavailable: "AI setup needs attention; contact your administrator",
};
const semantic: Record<AiStatus["semantic_search"], string> = {
  ready: "Enhanced search is ready; some sources may still be processing",
  not_configured: "Matches the words you enter",
  unavailable: "Enhanced search is unavailable; matches the words you enter",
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

  return <section className={`ai-status${detailed ? " ai-status-detailed" : ""}`} aria-label="Answer and search status">
    {!live ? <p className="ai-status-message">This is a preview. Answers and search results are examples.</p>
      : failed ? <p className="ai-status-message">We couldn’t check how answers and search are set up. Try again later or contact your administrator.</p>
        : status ? <dl className="ai-status-list">
          <div><dt>Answers</dt><dd>{routes[status.answer_route] ?? "Setup unknown"}</dd></div>
          <div><dt>Search</dt><dd>{semantic[status.semantic_search] ?? "Setup unknown"}</dd></div>
        </dl>
          : <p className="ai-status-message">Checking answers and search…</p>}
    {live && <details className="ai-status-help">
      <summary>About these features</summary>
      <div className="ai-status-help-content">
        <p>Rekha can find information in your sources and search for the words you enter without AI.</p>
        <p>Optional local AI can help select useful passages for answers. Enhanced search can also find related wording. Your administrator can help turn these on.</p>
        <p>AI providers can be unavailable when you ask a question. Always check the cited sources.</p>
        <details className="ai-status-admin">
          <summary>For administrators</summary>
          <p>Local AI answering is experimental and is not used for personal workspace owners. Cloud providers take priority when configured. Follow the setup guides and return here to check the status.</p>
          <ul>
            <li><a href="https://github.com/ashin-15/rekha/blob/main/docs/backend/vector-search.md">Set up enhanced search</a></li>
            <li><a href="https://github.com/ashin-15/rekha/blob/main/docs/backend/p10-model-comparison.md">Set up local AI answers</a></li>
          </ul>
        </details>
      </div>
    </details>}
  </section>;
}
