import type { ErrorCode } from "../contract";

export function workspaceMode(): "mock" | "live" {
  return process.env.AIGNITE_MODE === "mock" ? "mock" : "live";
}

export const noStore = { "Cache-Control": "no-store" };

const codes: Readonly<Record<number, ErrorCode>> = {
  400: "invalid_request",
  401: "unauthenticated",
  403: "forbidden",
  404: "not_found",
  409: "conflict",
  413: "too_large",
  415: "unsupported_format",
  422: "unprocessable",
  429: "rate_limited",
  500: "internal_error",
  503: "unavailable",
};

export function errorResponse(status: number, message: string, retryAfter?: string | null) {
  return Response.json(
    { code: codes[status] ?? "unavailable", message, request_id: crypto.randomUUID(), details: [] },
    { status, headers: retryAfter ? { ...noStore, "Retry-After": retryAfter } : noStore },
  );
}
