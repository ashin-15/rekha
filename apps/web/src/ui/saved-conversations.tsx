"use client";

import { Button } from "@/components/ui/button";

import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { Conversation, ConversationPage } from "../contract";
import type { CitationTarget } from "./evidence-dialog";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import { GroundedAnswer } from "./grounded-answer";

export function SavedConversations({ credential, open, searchPassages }: {
  credential?: string;
  open: (target: CitationTarget, trigger: HTMLButtonElement) => void;
  searchPassages: (question: string) => void;
}) {
  const [page, setPage] = useState<ConversationPage>();
  const [thread, setThread] = useState<Conversation>();
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState("");
  const [listError, setListError] = useState("");
  const [listRevision, setListRevision] = useState(0);
  const { start } = useLatestRequest();

  useEffect(() => {
    const controller = new AbortController();
    void workspaceRequest<ConversationPage>("conversations", credential, controller.signal).then(
      (result) => { if (!controller.signal.aborted) setPage(result); },
      (error: unknown) => { if (!controller.signal.aborted) setListError(errorMessage(error)); },
    );
    return () => controller.abort();
  }, [credential, listRevision]);

  async function run(operation: (signal: AbortSignal) => Promise<void>) {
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

  function openThread(id: string) {
    setThread(undefined);
    setDraft("");
    void run(async (signal) => {
      const result = await workspaceRequest<Conversation>(`conversations/${encodeURIComponent(id)}`, credential, signal);
      if (!signal.aborted) setThread(result);
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || pending) return;
    const operation = thread ? `conversations/${encodeURIComponent(thread.id)}/turns` : "conversations";
    void run(async (signal) => {
      const result = await workspaceRequest<Conversation>(operation, credential, signal, { question });
      if (signal.aborted) return;
      setThread(result);
      setDraft("");
      setListError("");
      setListRevision((value) => value + 1);
    });
  }

  function more(offset: number) {
    void run(async (signal) => {
      const result = await workspaceRequest<ConversationPage>(`conversations?offset=${offset}`, credential, signal);
      if (signal.aborted) return;
      setPage((previous) => ({
        items: [...(previous?.items ?? []), ...result.items.filter((item) =>
          !previous?.items.some(({ id }) => id === item.id),
        )],
        next_offset: result.next_offset,
      }));
    });
  }

  return (
    <div className="saved-conversations">
      <aside aria-label="Conversation history">
        <Button variant="outline" size="lg" type="button" disabled={pending} onClick={() => {
          setThread(undefined);
          setDraft("");
          setFailure("");
        }}>New conversation</Button>
        {listError && <>
          <p className="error" role="alert">{listError}</p>
          <button className="brief-link" type="button" onClick={() => {
            setListError("");
            setListRevision((value) => value + 1);
          }}>Retry history</button>
        </>}
        {!page && !listError && <p role="status">Loading conversations…</p>}
        {page?.items.length === 0 && <p className="muted">No saved conversations.</p>}
        <ul className="conversation-history">
          {page?.items.map(({ id, title }) => (
            <li key={id}>
              <button className="brief-link" type="button" aria-current={thread?.id === id ? "true" : undefined}
                disabled={pending} onClick={() => openThread(id)}>{title}</button>
            </li>
          ))}
        </ul>
        {page?.next_offset != null && (
          <button className="brief-link" type="button" disabled={pending}
            onClick={() => { if (page.next_offset != null) more(page.next_offset); }}>Load more conversations</button>
        )}
      </aside>
      <section aria-labelledby="conversation-heading">
        <h2 id="conversation-heading">{thread?.title ?? "New conversation"}</h2>
        {thread?.turns.map((turn) => (
          <article className="conversation-turn" key={turn.id}>
            <h3>{turn.question}</h3>
            {turn.answer ? <GroundedAnswer answer={turn.answer} open={open}
              searchPassages={() => searchPassages(turn.question)} /> :
              <p className="muted">This answer is unavailable because its source evidence is no longer accessible.</p>}
          </article>
        ))}
        {failure && <p className="error" role="alert">{failure}</p>}
        {pending && <p role="status">Working on the conversation…</p>}
        <form onSubmit={submit}>
          <label htmlFor="conversation-question">{thread ? "Follow-up question" : "Conversation question"}</label>
          <textarea id="conversation-question" rows={3} maxLength={1000} value={draft}
            onChange={(event) => setDraft(event.target.value)} required disabled={pending} />
          <Button size="lg" type="submit" disabled={pending || !draft.trim()}>Send question</Button>
        </form>
      </section>
    </div>
  );
}
