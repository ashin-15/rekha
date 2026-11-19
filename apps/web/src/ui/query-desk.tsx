"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import type { CitationTarget } from "./evidence-dialog";
import type { Evidence, QuestionResult, RequestBody, SearchResult } from "../contract";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import { FindingsDesk } from "./findings-desk";
import { ImpactDesk } from "./impact-desk";

type Mode = "search" | "question" | "impact" | "findings";
type Result = { mode: "search"; data: SearchResult } | { mode: "question"; data: QuestionResult };

function CitationButton({ evidence, open }: { evidence: Evidence; open: (target: CitationTarget) => void }) {
  return (
    <button className="citation" type="button" onClick={() => open({ id: evidence.id, versionId: evidence.source.version_id })}>
      Open citation<span className="sr-only"> from {evidence.source.title}</span>
    </button>
  );
}

function QueryResult({ result, open }: { result: Result; open: (target: CitationTarget) => void }) {
  if (result.mode === "search") {
    const { hits } = result.data;
    if (!hits.length) return <p className="empty">No matching sources. Try a different search term.</p>;
    return (
      <ol className="results-list">
        {hits.map(({ evidence, rank }) => (
          <li key={evidence.id} className="hit">
            <span className="rank" aria-label={`Search rank ${rank}`}>{rank}</span>
            <div>
              <h3>{evidence.source.title}</h3>
              <p className="passage">{evidence.quote}</p>
              <CitationButton evidence={evidence} open={open} />
            </div>
          </li>
        ))}
      </ol>
    );
  }
  const answer = result.data;
  if (answer.status === "abstained") {
    const title = {
      insufficient_evidence: "Insufficient evidence",
      conflicting_evidence: "Sources disagree",
      scope_required: "More context needed",
    }[answer.reason];
    return <div className="empty"><strong>{title}</strong><p>{answer.message}</p></div>;
  }
  const evidence = new Map(answer.evidence.map((item) => [item.id, item]));
  return (
    <ul className="results-list">
      {answer.claims.map((claim, index) => (
        <li key={index} className="answer-claim">
          <p>{claim.text}</p>
          <div className="claim-citations">
            {claim.evidence_ids.map((id) => {
              const citation = evidence.get(id);
              return citation ? <CitationButton key={id} evidence={citation} open={open} /> : (
                <span key={id} className="hint">Citation unavailable</span>
              );
            })}
          </div>
        </li>
      ))}
    </ul>
  );
}

export function QueryDesk({ credential, mock, open }: { credential?: string; mock: boolean; open: (target: CitationTarget) => void }) {
  const [mode, setMode] = useState<Mode>("search");
  const [input, setInput] = useState("");
  const [lastQuery, setLastQuery] = useState("");
  const [result, setResult] = useState<Result>();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { start: startRequest, cancel: cancelRequest } = useLatestRequest();
  const searching = mode === "search";

  function changeMode(next: Mode) {
    if (next === mode) return;
    cancelRequest();
    setMode(next);
    setPending(false);
    setFailure(undefined);
    setResult(undefined);
    setLastQuery("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const text = input.trim();
    if (!text || text.length > 1000) {
      setFailure(`Enter a ${searching ? "search term" : "question"} between 1 and 1,000 characters.`);
      return;
    }
    setPending(true);
    setFailure(undefined);
    setResult(undefined);
    setLastQuery(text);
    const signal = startRequest();
    try {
      let received: Result;
      if (mode === "search") {
        const body: RequestBody<"searchSources"> = { query: text, limit: 10 };
        received = { mode, data: await workspaceRequest<SearchResult>("search", credential, signal, body) };
      } else {
        const body: RequestBody<"answerQuestion"> = { question: text };
        received = { mode: "question", data: await workspaceRequest<QuestionResult>("questions", credential, signal, body) };
      }
      if (!signal.aborted) setResult(received);
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <section className="query-desk" aria-labelledby="query-heading">
      <div className="query-header">
        <h1 id="query-heading">Explore your sources</h1>
        <div className="modes" role="group" aria-label="Query mode">
          <button type="button" aria-pressed={searching} onClick={() => changeMode("search")}>Search</button>
          <button type="button" aria-pressed={mode === "question"} onClick={() => changeMode("question")}>Ask a question</button>
          <button type="button" aria-pressed={mode === "impact"} onClick={() => changeMode("impact")}>Trace impact</button>
          <button type="button" aria-pressed={mode === "findings"} onClick={() => changeMode("findings")}>Findings</button>
        </div>
      </div>
      {mode === "findings" ? (
        <FindingsDesk credential={credential} open={open} />
      ) : mode === "impact" ? (
        <ImpactDesk credential={credential} mock={mock} open={open} />
      ) : (
        <>
          <form onSubmit={submit} className="query-form">
            <label htmlFor="query">{searching ? "Search terms" : "Your question"}</label>
            <div className="query-entry">
              <input id="query" type="text" value={input} onChange={(event) => setInput(event.target.value)}
                maxLength={1000} autoComplete="off"
                placeholder={searching ? "For example, ordering checkout" : "What does Ordering need before checkout?"} />
              <button type="submit" className="primary" disabled={pending}>
                {searching ? "Search sources" : "Get answer"}
              </button>
            </div>
          </form>
          <section className="result-area" aria-labelledby="results-heading">
            <div className="results-header">
              <h2 id="results-heading">{searching ? "Search results" : "Answer"}</h2>
              {result?.mode === "search" && <span>{result.data.hits.length} {result.data.hits.length === 1 ? "match" : "matches"}</span>}
            </div>
            <div role="status" aria-live="polite">
              {pending && <p className="empty">{searching ? "Searching sources…" : "Finding supporting evidence…"}</p>}
              {!result && !failure && !pending && (
                <p className="empty">{searching ? "Enter a term to find matching passages." : "Ask a question to see an answer with citations."}</p>
              )}
              {result && <span className="sr-only">{`Result for ${lastQuery} is ready.`}</span>}
            </div>
            {failure && <p className="error" role="alert">{failure}</p>}
            <div aria-busy={pending}>{result && <QueryResult result={result} open={open} />}</div>
          </section>
        </>
      )}
    </section>
  );
}
