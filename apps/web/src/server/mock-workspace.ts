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
import { ID_PATTERN, MAX_UPLOAD_BYTES, uploadFormat } from "../contract";
import type { Job, RequestBody } from "../contract";
import { errorResponse, noStore } from "./workspace";

function json(data: unknown, status = 200) {
  return Response.json(data, { status, headers: noStore });
}

const evidenceExamples = new Map([
  orderingEvidence, invoicingEvidence, supportEvidence, orderingOwner, invoicingOwner, supportOwner,
].map((item) => [item.id, item]));

function mockImpact(data: Partial<RequestBody<"analyzeImpact">> | null) {
  const { root_entity_id: root, change, environment, as_of: asOf, max_depth: maxDepth = 3 } = data ?? {};
  if (typeof root !== "string" || !ID_PATTERN.test(root)
    || typeof change !== "string" || !change.trim() || change.length > 1000
    || (environment !== "production" && environment !== "staging" && environment !== "sandbox")
    || typeof asOf !== "string" || !asOf.endsWith("Z") || !Number.isFinite(Date.parse(asOf))
    || !Number.isInteger(maxDepth) || maxDepth < 1 || maxDepth > 3) {
    return errorResponse(422, "Check the impact request fields.");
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

export async function mockWorkspace(request: Request, [name, id]: string[]) {
  if (name === "ingestions") return mockIntake(request);
  if (name === "jobs" && id) return mockJob(id);
  if (name === "evidence") {
    const item = evidenceExamples.get(id);
    return item ? json(item) : errorResponse(404, "The requested resource was not found.");
  }
  if (name === "entities") {
    const { searchParams } = new URL(request.url);
    const query = searchParams.get("query")?.trim().toLowerCase() ?? "";
    const items = entityExample.items.filter(({ name, aliases }) =>
      [name, ...aliases].some((label) => label.toLowerCase().includes(query)),
    );
    return json({ items, next_cursor: null });
  }
  const data = await request.json();
  if (name === "impact-analyses") return mockImpact(data);
  const query = data?.[name === "search" ? "query" : "question"];
  if (typeof query !== "string" || !query.trim() || query.length > 1000) {
    return errorResponse(422, "Enter a query between 1 and 1000 characters.");
  }
  if (name === "search") {
    return json(/\b(ordering|checkout|legacy|session|token)\b/i.test(query) ? searchResult : emptySearch);
  }
  return json(query.trim().toLowerCase() === answeredRequest.question.toLowerCase() ? answered : {
    ...abstained, message: "The available mock source cannot support an answer to this question.",
  });
}
