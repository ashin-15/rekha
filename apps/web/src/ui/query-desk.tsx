"use client";

import { useLayoutEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import type { CitationTarget } from "./evidence-dialog";
import type { Evidence, QuestionResult, RequestBody, SearchResult } from "../contract";
import { WorkbenchIcon } from "./workbench-icon";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";

const modes = [
  { id: "search", label: "Search" },
  { id: "question", label: "Ask a question" },
] as const;
type Mode = (typeof modes)[number]["id"];
type SearchOrigin = NonNullable<RequestBody<"searchSources">["origin"]>;
type Result = { mode: "search"; data: SearchResult; origin?: SearchOrigin } | { mode: "question"; data: QuestionResult };

// Match the source labels in the citation dialog.
const originLabels: Record<Evidence["source"]["origin"], string> = {
  markdown_upload: "Markdown upload",
  text_upload: "Plain text upload",
  ticket_import: "Ticket export",
  message_import: "Message export",
  catalog_import: "Backstage catalog",
};

function CitationButton({ evidence, open }: { evidence: Evidence; open: (target: CitationTarget, trigger: HTMLButtonElement) => void }) {
  return (
    <button className="citation" type="button" onClick={(event) => open({ id: evidence.id, versionId: evidence.source.version_id }, event.currentTarget)}>
      Open citation<span className="sr-only"> from {evidence.source.title}</span><WorkbenchIcon name="arrow" />
    </button>
  );
}

function QueryResult({ result, open, searchPassages }: {
  result: Result;
  open: (target: CitationTarget, trigger: HTMLButtonElement) => void;
  searchPassages: () => void;
}) {
  if (result.mode === "search") {
    const { hits } = result.data;
    if (!hits.length) return <p className="empty">No matching sources. {result.origin
      ? "Try a different search term or select All origins."
      : "Try a different search term."}</p>;
    return (
      <ol className="results-list">
        {hits.map(({ evidence, rank }) => (
          <li key={evidence.id} className="hit">
            <span className="rank" aria-label={`Search rank ${rank}`}>{rank}</span>
            <div>
              <h3>{evidence.source.title}</h3>
              <p className="hit-origin">{originLabels[evidence.source.origin]}</p>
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
    return (
      <div className="empty abstention">
        <h3>{title}</h3>
        <p>{answer.message}</p>
        <button className="secondary" type="button" onClick={searchPassages}>Search source passages</button>
      </div>
    );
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

export function QueryDesk({ credential, open }: { credential?: string; open: (target: CitationTarget, trigger: HTMLButtonElement) => void }) {
  const [mode, setMode] = useState<Mode>("search");
  const [input, setInput] = useState("");
  const [origin, setOrigin] = useState<SearchOrigin | "">("");
  const [lastQuery, setLastQuery] = useState("");
  const [result, setResult] = useState<Result>();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const queryInput = useRef<HTMLInputElement>(null);
  const focusSearchInput = useRef(false);
  const { start: startRequest, cancel: cancelRequest } = useLatestRequest();
  const searching = mode === "search";

  useLayoutEffect(() => {
    if (searching && focusSearchInput.current) {
      focusSearchInput.current = false;
      queryInput.current?.focus();
    }
  }, [searching]);

  function changeMode(next: Mode) {
    if (next === mode) return;
    cancelRequest();
    setMode(next);
    setPending(false);
    setFailure(undefined);
    setResult(undefined);
    setLastQuery("");
  }

  function searchPassages() {
    focusSearchInput.current = true;
    setInput(lastQuery);
    setOrigin("");
    changeMode("search");
  }

  function moveTab(event: KeyboardEvent<HTMLDivElement>) {
    const next = event.key === "Home" ? "search" : event.key === "End" ? "question"
      : event.key === "ArrowLeft" || event.key === "ArrowRight"
        ? searching ? "question" : "search" : undefined;
    if (!next) return;
    event.preventDefault();
    changeMode(next);
    event.currentTarget.querySelector<HTMLButtonElement>(`#query-tab-${next}`)?.focus();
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
        if (origin) body.origin = origin;
        received = { mode, origin: body.origin, data: await workspaceRequest<SearchResult>("search", credential, signal, body) };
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
    <div className="query-desk">
      <div className="query-header">
        <div className="modes" role="tablist" aria-label="Query mode" onKeyDown={moveTab}>
          {modes.map(({ id, label }) => (
            <button key={id} id={`query-tab-${id}`} type="button" role="tab"
              aria-selected={mode === id} tabIndex={mode === id ? 0 : -1} onClick={() => changeMode(id)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <div role="tabpanel" aria-labelledby={`query-tab-${mode}`}>
        <form onSubmit={submit} className="query-form" role={searching ? "search" : undefined}>
          <div className="query-entry">
            <div className="query-field">
              <label htmlFor="query">{searching ? "Search terms" : "Your question"}</label>
              <div className="query-input" data-search={searching}>
                {searching && <WorkbenchIcon name="search" />}
                <input ref={queryInput} id="query" name={searching ? "query" : "question"} type="text" value={input}
                  onChange={(event) => setInput(event.target.value)} maxLength={1000} autoComplete="off"
                  placeholder={searching ? "For example, ordering checkout" : "What does Ordering need before checkout?"} />
              </div>
            </div>
            {searching && (
              <div className="query-origin">
                <label htmlFor="query-origin">Source origin</label>
                <select id="query-origin" name="origin" value={origin}
                  onChange={(event) => setOrigin(event.target.value as SearchOrigin | "")}>
                  <option value="">All origins</option>
                  {Object.entries(originLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </div>
            )}
            <button type="submit" className="primary" disabled={pending}>
              {searching ? "Search sources" : "Get answer"}
            </button>
          </div>
        </form>
        <section className="result-area" aria-labelledby="results-heading">
          <div className="results-header">
            <h2 id="results-heading">{searching ? "Search results" : "Answer"}</h2>
            {result?.mode === "search" && <span>
              {result.origin && `${originLabels[result.origin]} · `}
              {result.data.hits.length} {result.data.hits.length === 1 ? "match" : "matches"}
            </span>}
          </div>
          <div role="status" aria-live="polite">
            {pending && <p className="empty">{searching ? "Searching sources…" : "Finding supporting evidence…"}</p>}
            {!result && !failure && !pending && (
              <p className="empty">{searching ? "Enter a term to find matching passages." : "Ask a question to see an answer with citations."}</p>
            )}
            {result && <span className="sr-only">{`Result for ${lastQuery} is ready.`}</span>}
          </div>
          {failure && <p className="error" role="alert">{failure}</p>}
          <div aria-busy={pending}>{result && <QueryResult result={result} open={open} searchPassages={searchPassages} />}</div>
        </section>
      </div>
    </div>
  );
}
