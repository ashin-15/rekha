import { useEffect, useRef } from "react";

const failureMessages: Readonly<Record<number, string>> = {
  400: "The request could not be read. Check your input and try again.",
  401: "Your session could not be verified. Sign in again or contact your workspace administrator.",
  403: "This action is unavailable to your session.",
  404: "The requested item is unavailable.",
  409: "The item changed. Refresh and try again.",
  413: "The file exceeds the 2 MiB limit.",
  415: "Choose Markdown, plain text, a JSON export, or a Backstage YAML snapshot.",
  422: "Check the file or request fields and try again.",
  429: "Too many requests. Try again in a moment.",
};

export class WorkspaceError extends Error {
  constructor(readonly status: number, readonly retryAfter?: string | null) {
    super(failureMessages[status] ?? "The API is temporarily unavailable. Try again.");
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof WorkspaceError
    ? error.message
    : "The request could not finish. Check your connection and try again.";
}

export function useLatestRequest() {
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  return {
    cancel: () => active.current?.abort(),
    start() {
      active.current?.abort();
      const controller = new AbortController();
      active.current = controller;
      return controller.signal;
    },
  };
}

export async function workspaceRequest<Result>(
  path: string,
  credential: string | undefined,
  signal: AbortSignal,
  submission?: FormData | Record<string, unknown> | "DELETE",
): Promise<Result> {
  const headers = new Headers({ Accept: "application/json", "X-Rekha-Workspace": "1" });
  if (credential) headers.set("Authorization", `Bearer ${credential}`);
  const payload = submission === "DELETE" ? undefined : submission;
  if (payload && !(payload instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`/api/workspace/${path}`, {
    method: submission === "DELETE" ? "DELETE" : payload ? "POST" : "GET",
    headers,
    body: payload instanceof FormData ? payload : payload ? JSON.stringify(payload) : undefined,
    cache: "no-store",
    signal,
  });
  if (!response.ok) throw new WorkspaceError(response.status, response.headers.get("Retry-After"));
  const result: unknown = await response.json();
  if (!result || typeof result !== "object" || Array.isArray(result)) {
    throw new WorkspaceError(503);
  }
  return result as Result;
}
