import ownershipGapExample from "../../../../packages/contracts/examples/0.1.0/listIssues-response-ownership-gap.json";
import documentExample from "../../../../packages/contracts/examples/0.1.0/listDocuments-response-ok.json";
import conflictExample from "../../../../packages/contracts/examples/0.1.0/listIssues-response-ok.json";
import freshnessExample from "../../../../packages/contracts/examples/0.1.0/listIssues-response-freshness.json";
import edgeReviewExample from "../../../../packages/contracts/examples/0.1.0/listIssues-response-edge-review.json";
import reviewExample from "../../../../packages/contracts/examples/0.1.0/reviewIssue-response-ok.json";
import conflictA from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-conflict-a.json";
import conflictB from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-conflict-b.json";
import freshnessEvidence from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-freshness.json";
import graphExample from "../../../../packages/contracts/examples/0.1.0/getEntityGraph-response-ok.json";
import entityExample from "../../../../packages/contracts/examples/0.1.0/listEntities-response-ok.json";
import acceptedUpload from "../../../../packages/contracts/examples/0.1.0/createIngestion-response-ok.json";
import partialUpload from "../../../../packages/contracts/examples/0.1.0/createIngestion-response-partial.json";
import runningJob from "../../../../packages/contracts/examples/0.1.0/getJob-response-running.json";
import partialJob from "../../../../packages/contracts/examples/0.1.0/getJob-response-partial.json";
import orderingEvidence from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-ordering.json";
import invoicingEvidence from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-invoicing.json";
import supportEvidence from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-support.json";
import orderingOwner from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-ordering-owner.json";
import invoicingOwner from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-invoicing-owner.json";
import supportOwner from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-support-owner.json";
import searchResult from "../../../../packages/contracts/examples/0.1.0/searchSources-response-ok.json";
import emptySearch from "../../../../packages/contracts/examples/0.1.0/searchSources-response-empty.json";
import answeredRequest from "../../../../packages/contracts/examples/0.1.0/answerQuestion-request-ok.json";
import answered from "../../../../packages/contracts/examples/0.1.0/answerQuestion-response-answered.json";
import abstained from "../../../../packages/contracts/examples/0.1.0/answerQuestion-response-abstained.json";
import impactExample from "../../../../packages/contracts/examples/0.1.0/analyzeImpact-response-ok.json";
import emptyImpact from "../../../../packages/contracts/examples/0.1.0/analyzeImpact-response-empty.json";
import catalogIntake from "../../../../packages/contracts/examples/0.1.0/createIngestion-request-catalog.json";
import catalogImpact from "../../../../packages/contracts/examples/0.1.0/analyzeImpact-response-catalog.json";
import catalogDependency from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-catalog-dependency.json";
import catalogOwner from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-catalog-owner.json";
import relatedCatalog from "../../../../packages/contracts/examples/0.1.0/createIngestion-request-related-catalog.json";
import relatedExample from "../../../../packages/contracts/examples/0.1.0/listRelatedWork-response-ok.json";
import relatedApiConsumer from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-related-api-consumer.json";
import relatedApiProvider from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-related-api-provider.json";
import relatedTicket from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-related-ticket.json";
import relatedDecision from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-related-decision.json";
import { ID_PATTERN, MAX_UPLOAD_BYTES, uploadFormat } from "../contract";
import type { EntityPage, Job, RelatedWorkPage, RequestBody } from "../contract";
import { errorResponse, noStore } from "./workspace";

function json(data: unknown, status = 200) {
  return Response.json(data, { status, headers: noStore });
}

const evidenceExamples = new Map([
  orderingEvidence, invoicingEvidence, supportEvidence, orderingOwner, invoicingOwner, supportOwner,
  conflictA, conflictB, freshnessEvidence, catalogDependency, catalogOwner,
  relatedApiConsumer, relatedApiProvider, relatedTicket, relatedDecision,
].map((item) => [item.id, item]));

const searchOrigins: ReadonlySet<unknown> = new Set<NonNullable<RequestBody<"searchSources">["origin"]>>([
  "markdown_upload", "text_upload", "ticket_import", "message_import", "catalog_import",
]);

const relatedPage = relatedExample as RelatedWorkPage;
const relatedEntities: EntityPage["items"] = [
  { id: relatedPage.entity_id, name: "component:commerce/checkout", kind: "system", environment: "production", aliases: [] },
  ...relatedPage.items.flatMap((item) => "api_entity_id" in item ? [{
    id: item.api_entity_id,
    name: item.type === "consumes_api" ? "api:commerce/payments" : "api:commerce/refunds",
    kind: "system" as const,
    environment: "production" as const,
    aliases: [],
  }] : []),
];
const mockEntities = [...entityExample.items, ...catalogImpact.entities, ...relatedEntities];

function mockRelatedWork(request: Request, entityId: string) {
  if (!mockEntities.some(({ id }) => id === entityId)) {
    return errorResponse(404, "The requested resource was not found.");
  }
  const items = entityId === relatedPage.entity_id ? relatedPage.items
    : relatedPage.items.filter((item) => "api_entity_id" in item && item.api_entity_id === entityId);
  const { searchParams } = new URL(request.url);
  const limit = Number(searchParams.get("limit") ?? "20");
  const cursor = searchParams.get("cursor");
  const [offsetValue, ...scope] = cursor?.split(".") ?? [];
  const offset = cursor === null ? 0 : Number(offsetValue);
  const cursorScope = [entityId, limit].join(".");
  if (!Number.isInteger(limit) || limit < 1 || limit > 100
    || (cursor !== null && (!Number.isInteger(offset) || offset < 1 || offset >= items.length || scope.join(".") !== cursorScope))) {
    return errorResponse(422, "Check the related-work request.");
  }
  const end = offset + limit;
  return json({
    entity_id: entityId,
    items: items.slice(offset, end),
    next_cursor: end < items.length ? `${end}.${cursorScope}` : null,
  });
}

function mockImpact(data: Partial<RequestBody<"analyzeImpact">> | null) {
  const { root_entity_id: root, change, environment, as_of: asOf, max_depth: maxDepth = 3 } = data ?? {};
  if (typeof root !== "string" || !ID_PATTERN.test(root)
    || typeof change !== "string" || !change.trim() || change.length > 1000
    || (environment !== "production" && environment !== "staging" && environment !== "sandbox")
    || typeof asOf !== "string" || !asOf.endsWith("Z") || !Number.isFinite(Date.parse(asOf))
    || !Number.isInteger(maxDepth) || maxDepth < 1 || maxDepth > 3) {
    return errorResponse(422, "Check the impact request fields.");
  }
  if (root === catalogImpact.root_entity_id && environment === catalogImpact.environment) {
    return json({ ...catalogImpact, as_of: asOf, limits: { ...catalogImpact.limits, max_depth: maxDepth } });
  }
  const relatedEntity = relatedEntities.find(({ id }) => id === root);
  if (relatedEntity?.environment === environment) {
    return json({
      ...emptyImpact, root_entity_id: root, environment, as_of: asOf, entities: [relatedEntity],
      limits: { ...emptyImpact.limits, max_depth: maxDepth },
    });
  }
  if (root !== impactExample.root_entity_id || environment !== impactExample.environment) {
    return errorResponse(404, "The requested resource was not found.");
  }
  if (Date.parse(asOf) !== Date.parse(impactExample.as_of)) {
    return json({ ...emptyImpact, as_of: asOf, limits: { ...emptyImpact.limits, max_depth: maxDepth } });
  }

  const truncated = impactExample.paths.some((path) => path.edge_ids.length > maxDepth);
  const limits = { ...impactExample.limits, max_depth: maxDepth, truncated, cutoff_reasons: truncated ? ["depth"] : [] };
  if (!truncated) return json({ ...impactExample, as_of: asOf, limits });

  // The single contract snapshot has one direct path and one two-hop path.
  const paths = impactExample.paths.map((path) => ({
    entity_ids: path.entity_ids.slice(0, maxDepth + 1),
    edge_ids: path.edge_ids.slice(0, maxDepth),
  }));
  const traversed = new Set(paths.flatMap((path) => path.entity_ids));
  const owners = impactExample.owners.filter((owner) => traversed.has(owner.entity_id));
  const visible = new Set([...traversed, ...owners.map((owner) => owner.owner_entity_id)]);
  const edgeIds = new Set(paths.flatMap((path) => path.edge_ids));
  return json({
    ...impactExample,
    as_of: asOf,
    limits,
    paths,
    owners,
    entities: impactExample.entities.filter((entity) => visible.has(entity.id)),
    edges: impactExample.edges.filter((edge) => edgeIds.has(edge.id)),
  });
}

function exportCounts(data: unknown) {
  if (!data || typeof data !== "object" || !("version" in data) || data.version !== "1"
    || !("records" in data) || !Array.isArray(data.records)
    || data.records.length === 0 || data.records.length > 50) {
    return;
  }
  const keys = new Set<string>();
  const rejected: { input_index: number; code: "duplicate_source_key"; message: string }[] = [];
  for (const [index, row] of data.records.entries()) {
    if (!row || typeof row.source_key !== "string" || !ID_PATTERN.test(row.source_key)
      || (row.kind !== "ticket" && row.kind !== "message")
      || typeof row.title !== "string" || !row.title.trim()
      || typeof row.text !== "string" || !row.text.trim()) {
      return;
    }
    const key = `${row.kind}:${row.source_key}`;
    if (keys.has(key)) rejected.push({ ...partialUpload.rejected_sources[0], code: "duplicate_source_key", input_index: index });
    keys.add(key);
  }
  return { total: data.records.length, rejected };
}

function mockJobId(kind: string, total: number) {
  return `mock_${kind}_${total}_${Date.now()}`;
}

async function mockIntake(request: Request) {
  const data = await request.formData();
  const file = data.get("file");
  if (!(file instanceof File)) return errorResponse(422, "Choose a source file.");
  if (file.size > MAX_UPLOAD_BYTES) return errorResponse(413, "The file exceeds 2 MiB.");
  const format = uploadFormat(file.name);
  if (!format || data.get("format") !== format) return errorResponse(415, "Unsupported file format.");
  if (format === "backstage_yaml") {
    const text = (await file.text()).replace(/\r\n?/g, "\n");
    if (data.has("source_key") || (text !== catalogIntake.file && text !== relatedCatalog.file)) {
      return errorResponse(422, "Use the synthetic Backstage catalog example in mock mode.");
    }
    return json({ ...acceptedUpload, job_id: mockJobId("plain", 1) }, 202);
  }
  if (format !== "export_json") {
    const key = data.get("source_key");
    if (typeof key !== "string" || !ID_PATTERN.test(key) || file.size === 0)
      return errorResponse(422, "Check the source key and file.");
    const kind = file.name === "indexing-failure.md" ? "failed" : "plain";
    return json({ ...acceptedUpload, job_id: mockJobId(kind, 1) }, 202);
  }

  let dataCounts;
  try {
    dataCounts = exportCounts(JSON.parse(await file.text()));
  } catch {
    return errorResponse(422, "The file is not a valid JSON export.");
  }
  if (!dataCounts) return errorResponse(422, "Check the JSON export structure.");

  const { total, rejected } = dataCounts;
  // Mock job status is stateless. Encode the rejected row positions as a bitset.
  const rejectedRows = rejected.reduce((mask, row) => mask | (1n << BigInt(row.input_index)), 0n);
  return json({ job_id: `${mockJobId("export", total)}_${rejectedRows.toString(36)}`, rejected_sources: rejected }, 202);
}

function mockJob(id: string) {
  const matched = /^mock_(plain|export|failed)_(\d{1,2})_(\d{13})(?:_([0-9a-z]{1,10}))?$/.exec(id);
  if (!matched) return errorResponse(404, "The requested resource was not found.");
  const [, kind, total, time, rejectedMask = "0"] = matched;
  const count = Number(total);
  const started = Number(time);
  const mask = BigInt(Number.parseInt(rejectedMask, 36));
  const errors: Job["errors"] = [];
  const failed = kind === "failed";
  if (failed) errors.push({ input_index: 0, code: "indexing_failed", message: "The source could not be indexed." });
  for (let index = 0; index < count; index++) {
    if (mask & (1n << BigInt(index))) {
      errors.push({ ...partialJob.errors[0], code: "duplicate_source_key", input_index: index });
    }
  }
  const running = Date.now() - started < 2_000;
  const job: Job = {
    id,
    kind: "ingestion",
    status: running ? "running" : failed ? "failed" : errors.length ? "partial_failure" : "succeeded",
    counts: { total: count, unchanged: 0, failed: running ? 0 : errors.length, succeeded: running ? 0 : count - errors.length },
    errors: running ? [] : errors,
    created_at: new Date(started).toISOString(),
    updated_at: new Date(started + (running ? 0 : 2_000)).toISOString(),
  };
  return json({ ...runningJob, ...job });
}

const mockIssues = [...conflictExample.items, ...freshnessExample.items, ...edgeReviewExample.items, ...ownershipGapExample.items];

async function mockFindings(request: Request, id?: string) {
  const cookies = new Map((request.headers.get("cookie") ?? "").split(";").map((pair) => {
    const [key, value] = pair.trim().split("=", 2);
    return [key, value];
  }));
  const reviewKey = (issueId: string) => `aignite_mock_review_${issueId}`;
  const items = mockIssues.map((issue) => {
    const decision = cookies.get(reviewKey(issue.id));
    return decision === "accept" || decision === "reject"
      ? { ...issue, review_status: decision === "accept" ? "accepted" : "rejected" }
      : issue;
  });

  if (new URL(request.url).pathname.endsWith("/workspace-summary")) {
    const counts = { conflict: 0, freshness: 0, edge_review: 0, ownership_gap: 0 };
    for (const issue of items) {
      if (issue.review_status === "open") counts[issue.kind as keyof typeof counts]++;
    }
    return json({ open_findings: counts, failed_ingestions: [] });
  }

  if (request.method === "POST") {
    const issue = items.find((item) => item.id === id);
    if (!issue) return errorResponse(404, "The requested resource was not found.");
    if (issue.review_status !== "open") return errorResponse(409, "The item changed.");
    const { decision, reason } = (await request.json()) ?? {};
    if ((decision !== "accept" && decision !== "reject") || typeof reason !== "string"
      || !reason.trim() || Array.from(reason).length > 1000) {
      return errorResponse(422, "Check the review fields.");
    }
    const response = json({
      ...reviewExample, id: `review_mock_${issue.id}`, issue_id: issue.id, decision, reason,
    }, 201);
    response.headers.set("Set-Cookie", `${reviewKey(issue.id)}=${decision}; Path=/api/workspace; HttpOnly; SameSite=Strict`);
    return response;
  }

  const params = new URL(request.url).searchParams;
  const kind = params.get("kind");
  const status = params.get("status");
  const limit = Number(params.get("limit") ?? "20");
  const includeGaps = params.get("include_ownership_gaps") === "true";
  const matches = items.filter((issue) =>
    (kind ? issue.kind === kind : includeGaps || issue.kind !== "ownership_gap")
      && (!status || issue.review_status === status),
  );
  const cursor = params.get("cursor");
  const offset = cursor === null ? 0 : Number(cursor);
  if ((kind !== null && !mockIssues.some((item) => item.kind === kind))
    || (status !== null && !["open", "accepted", "rejected"].includes(status))
    || !Number.isInteger(limit) || limit < 1 || limit > 100
    || (cursor !== null && (!Number.isInteger(offset) || offset < 1 || offset >= matches.length))) {
    return errorResponse(422, "Check the finding filters.");
  }
  return json({
    items: matches.slice(offset, offset + limit),
    next_cursor: offset + limit < matches.length ? String(offset + limit) : null,
  });
}

export async function mockWorkspace(request: Request, [name, id, action]: string[]) {
  if (name === "entities" && action === "graph") {
    const root = graphExample.entities.find((entity) => entity.id === id);
    if (!root) return errorResponse(404, "The requested resource was not found.");
    const value = new URL(request.url).searchParams.get("depth") ?? "1";
    if (!/^[0-3]$/.test(value)) return errorResponse(422, "Choose a depth from 0 to 3.");
    const depth = Number(value);
    const ids = new Set([root.id]);
    for (let hop = 0; hop < depth; hop += 1) {
      const current = new Set(ids);
      for (const edge of graphExample.edges) {
        if (current.has(edge.from_entity_id)) ids.add(edge.to_entity_id);
        if (current.has(edge.to_entity_id)) ids.add(edge.from_entity_id);
      }
    }
    return json({
      root_entity_id: root.id,
      entities: graphExample.entities.filter(({ id: entityId }) => ids.has(entityId)),
      edges: graphExample.edges.filter((edge) => ids.has(edge.from_entity_id) && ids.has(edge.to_entity_id)),
      limits: { ...graphExample.limits, max_depth: depth },
    });
  }
  if (name === "documents") {
    return json({ ...documentExample, items: documentExample.items.map((item) => ({
      ...item, can_delete: false, replacement_format: null,
    })) });
  }
  if (name === "issues" || name === "workspace-summary") return mockFindings(request, id);
  if (name === "ingestions") return mockIntake(request);
  if (name === "jobs" && id) return mockJob(id);
  if (name === "evidence") {
    const item = evidenceExamples.get(id);
    return item ? json(item) : errorResponse(404, "The requested resource was not found.");
  }
  if (name === "entities") {
    if (action === "related-work") return mockRelatedWork(request, id);
    const { searchParams } = new URL(request.url);
    const query = searchParams.get("query")?.trim().toLowerCase() ?? "";
    const items = mockEntities.filter(({ name, aliases }) =>
      [name, ...aliases].some((label) => label.toLowerCase().includes(query)),
    );
    const limit = Number(searchParams.get("limit") ?? "20");
    if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
      return errorResponse(422, "Invalid entity limit.");
    }
    return json({ items: items.slice(0, limit), next_cursor: null });
  }
  const data = await request.json();
  if (name === "impact-analyses") return mockImpact(data);
  const query = data?.[name === "search" ? "query" : "question"];
  if (typeof query !== "string" || !query.trim() || query.length > 1000) {
    return errorResponse(422, "Enter a query between 1 and 1000 characters.");
  }
  if (name === "search") {
    const { origin, limit = 10 } = data;
    if ((origin !== undefined && !searchOrigins.has(origin))
      || !Number.isInteger(limit) || limit < 1 || limit > 20) {
      return errorResponse(422, "Check the file or request fields.");
    }
    if ((origin === undefined || origin === "catalog_import") && /commerce\/checkout|component:identity/i.test(query)) {
      return json({ hits: [catalogDependency, catalogOwner].slice(0, limit).map((evidence, index) => ({ rank: index + 1, evidence })) });
    }
    if (!/\b(ordering|checkout|legacy|session|token)\b/i.test(query)) return json(emptySearch);
    const hits = searchResult.hits
      .filter(({ evidence }) => origin === undefined || evidence.source.origin === origin)
      .slice(0, limit)
      .map((hit, index) => ({ ...hit, rank: index + 1 }));
    return json({ ...searchResult, hits });
  }
  return json(query.trim().toLowerCase() === answeredRequest.question.toLowerCase() ? answered : {
    ...abstained, message: "The available mock source cannot support an answer to this question.",
  });
}
