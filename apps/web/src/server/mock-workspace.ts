import acceptedUpload from "../../../../packages/contracts/examples/0.1.0/createIngestion-response-ok.json";
import partialUpload from "../../../../packages/contracts/examples/0.1.0/createIngestion-response-partial.json";
import runningJob from "../../../../packages/contracts/examples/0.1.0/getJob-response-running.json";
import partialJob from "../../../../packages/contracts/examples/0.1.0/getJob-response-partial.json";
import orderingEvidence from "../../../../packages/contracts/examples/0.1.0/getEvidence-response-ordering.json";
import searchResult from "../../../../packages/contracts/examples/0.1.0/searchSources-response-ok.json";
import emptySearch from "../../../../packages/contracts/examples/0.1.0/searchSources-response-empty.json";
import answeredRequest from "../../../../packages/contracts/examples/0.1.0/answerQuestion-request-ok.json";
import answered from "../../../../packages/contracts/examples/0.1.0/answerQuestion-response-answered.json";
import abstained from "../../../../packages/contracts/examples/0.1.0/answerQuestion-response-abstained.json";
import { ID_PATTERN, MAX_UPLOAD_BYTES, uploadFormat } from "../contract";
import type { Job } from "../contract";
import { errorResponse, noStore } from "./workspace";

function json(data: unknown, status = 200) {
  return Response.json(data, { status, headers: noStore });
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
    return id === orderingEvidence.id ? json(orderingEvidence)
      : errorResponse(404, "The requested resource was not found.");
  }
  const data = await request.json();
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
