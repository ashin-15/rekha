import { CREDENTIAL_PATTERN, ID_PATTERN, MAX_UPLOAD_BYTES } from "../../../../src/contract";
import { accountRequired, workspaceCredential, workspaceIdentity } from "../../../../src/server/auth";
import { mockWorkspace } from "../../../../src/server/mock-workspace";
import { errorResponse, noStore, workspaceMode } from "../../../../src/server/workspace";

type Context = { params: Promise<{ operation: string[] }> };

async function readWithinLimit(stream: ReadableStream<Uint8Array>, limit: number) {
  const reader = stream.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) {
        await reader.cancel();
        return;
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return bytes.buffer;
}

async function handle(request: Request, context: Context) {
  const { operation } = await context.params;
  const [name, id] = operation;
  const isPost = request.method === "POST";
  const isGet = request.method === "GET";
  const entityLookup = isGet && operation.length === 1 && name === "entities";
  const entityGraph = isGet && operation.length === 3 && name === "entities"
    && ID_PATTERN.test(id) && operation[2] === "graph";
  const relatedWork = isGet && operation.length === 3 && name === "entities"
    && ID_PATTERN.test(id) && operation[2] === "related-work";
  const webdav = operation.length === 2 && name === "connectors" && id === "webdav";
  const webdavRun = isPost && operation.length === 3 && name === "connectors"
    && id === "webdav" && operation[2] === "runs";
  const conversations = operation.length === 1 && name === "conversations";
  const conversation = isGet && operation.length === 2 && name === "conversations" && ID_PATTERN.test(id);
  const conversationTurn = isPost && operation.length === 3 && name === "conversations"
    && ID_PATTERN.test(id) && operation[2] === "turns";
  const inventory = isGet && operation.length === 1 && name === "documents";
  const summary = isGet && operation.length === 1 && name === "workspace-summary";
  const issueLookup = isGet && operation.length === 1 && name === "issues";
  const review = isPost && operation.length === 3 && name === "issues"
    && ID_PATTERN.test(id) && operation[2] === "reviews";
  const aiSettings = operation.length === 2 && name === "ai" && id === "settings";
  const aiStatus = isGet && operation.length === 2 && name === "ai" && id === "status";
  const aiKeys = operation.length === 2 && name === "ai" && id === "keys";
  const aiKey = name === "ai" && id === "keys" && ID_PATTERN.test(operation[2] ?? "");
  const aiTest = operation.length === 4 && aiKey && operation[3] === "test";
  const documentSummary = operation.length === 3 && name === "documents"
    && ID_PATTERN.test(id) && operation[2] === "summary";
  const deleteAiKey = operation.length === 3 && aiKey;
  const aiAction = aiSettings || aiKeys || aiTest || documentSummary || deleteAiKey;
  const allowed = isPost
    ? aiSettings || aiKeys || aiTest || documentSummary || webdav || webdavRun || conversations || conversationTurn || review || (operation.length === 1 && (name === "ingestions" || name === "search" || name === "questions" || name === "impact-analyses"))
    : isGet
      ? aiStatus || aiSettings || webdav || conversations || conversation || inventory || summary || issueLookup || entityLookup || entityGraph || relatedWork || (operation.length === 2 && (name === "jobs" || name === "evidence") && ID_PATTERN.test(id))
      : request.method === "DELETE" && (deleteAiKey || (operation.length === 2 && name === "documents" && ID_PATTERN.test(id)));
  if (!allowed) return errorResponse(404, "The requested resource was not found.");

  const mock = workspaceMode() === "mock";
  if (aiAction && (mock || (!accountRequired && !(isGet && aiSettings) && !documentSummary))) return errorResponse(404, "AI settings are unavailable.");
  let authorization = "";
  let accountId: string | undefined;
  if (accountRequired) {
    const identity = await workspaceIdentity();
    if (identity.status === "unavailable") return errorResponse(503, "Account sign-in is unavailable.");
    if (identity.status === "signed-out") return errorResponse(401, "Sign in to Rekha.");
    if (identity.status === "denied") return errorResponse(403, "This account cannot access the workspace.");
    if (!isGet && request.headers.get("x-rekha-workspace") !== "1") {
      return errorResponse(403, "Open Rekha to complete this action.");
    }
    accountId = identity.id;
  } else if (!mock) {
    authorization = request.headers.get("authorization") ?? "";
    if (!authorization.startsWith("Bearer ") || !CREDENTIAL_PATTERN.test(authorization.slice(7))) {
      return errorResponse(401, "A valid session is required.");
    }
  }

  const mediaType = request.headers.get("content-type") ?? "";
  let body: ArrayBuffer | undefined;
  if (isPost) {
    const maxBody = name === "ingestions" ? MAX_UPLOAD_BYTES + 16_384 : 16_384;
    const requiredType = name === "ingestions" ? "multipart/form-data" : "application/json";
    if (mediaType.split(";", 1)[0].trim().toLowerCase() !== requiredType) {
      return errorResponse(415, "Unsupported request format.");
    }
    if (Number(request.headers.get("content-length")) > maxBody) {
      return errorResponse(413, "The request exceeds the allowed size.");
    }
    if (!request.body) return errorResponse(400, "The request body is required.");
    try {
      body = await readWithinLimit(request.body, maxBody);
      if (!body) return errorResponse(413, "The request exceeds the allowed size.");
    } catch {
      return errorResponse(400, "The request could not be read.");
    }
  }
  const headers = new Headers({ Accept: "application/json" });
  if (isPost) headers.set("Content-Type", mediaType);
  if (mock) {
    if (request.method === "DELETE") return errorResponse(404, "The requested resource was not found.");
    const cookie = request.headers.get("cookie");
    if ((name === "issues" || summary) && cookie) headers.set("Cookie", cookie);
    try {
      return await mockWorkspace(new Request(request.url, { method: request.method, headers, body }), operation);
    } catch {
      return errorResponse(400, "The request could not be read.");
    }
  }

  if (accountId !== undefined) {
    const credential = workspaceCredential(accountId);
    if (!credential) return errorResponse(503, "Workspace access is temporarily unavailable.");
    authorization = `Bearer ${credential}`;
  }

  const usesProvider = isPost && (aiTest || documentSummary || conversations || conversationTurn
    || (operation.length === 1 && name === "questions"));
  const base = process.env.AIGNITE_API_BASE_URL ?? "http://127.0.0.1:8000";
  try {
    const url = new URL(`${base.replace(/\/+$/, "")}/v1/${operation.join("/")}`);
    if (conversations || inventory || entityLookup || issueLookup || entityGraph || relatedWork) {
      const query = new URL(request.url).searchParams;
      const keys = conversations ? ["offset"] : issueLookup ? ["kind", "status", "cursor", "limit", "include_ownership_gaps"]
        : entityLookup ? ["query", "cursor", "limit"] : entityGraph ? ["depth"] : ["cursor", "limit"];
      for (const key of keys) {
        const value = query.get(key);
        if (value !== null) url.searchParams.set(key, value);
      }
    }
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
      return errorResponse(503, "The API is unavailable.");
    }
    headers.set("Authorization", authorization);
    const response = await fetch(url, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(usesProvider ? 80_000 : 30_000)]),
    });
    // The UI reads status for failures. Never return upstream error details to the browser.
    if (!response.ok) {
      if (response.status === 404) return errorResponse(404, "The requested resource was not found.");
      const retryAfter = name === "ingestions" || name === "jobs" ? response.headers.get("Retry-After") : null;
      return errorResponse(response.status, "The API could not complete the request.", retryAfter);
    }
    if (!response.headers.get("content-type")?.toLowerCase().startsWith("application/json")) {
      return errorResponse(503, "The API sent an unexpected response.");
    }
    return new Response(response.body, {
      status: response.status,
      headers: { ...noStore, "Content-Type": "application/json" },
    });
  } catch {
    return errorResponse(503, "The API is unavailable.");
  }
}

export const POST = handle;
export const GET = handle;
export const DELETE = handle;
