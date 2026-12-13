import type { components, operations } from "./generated/contract";

type Schema = components["schemas"];

export type AiSettings = Schema["AiSettings"];
export type AiStatus = Schema["AiStatus"];
export type AiKeyInput = Schema["AiKeyInput"];
export type DocumentSummary = Schema["DocumentSummary"];
export type Evidence = Schema["Evidence"];
export type Job = Schema["Job"];
export type JobAccepted = Schema["JobAccepted"];
export type Ingestion = Schema["IngestionAccepted"];
export type SourceFailure = Schema["SourceFailure"];
export type SearchResult = Schema["SearchResult"];
export type Conversation = Schema["Conversation"];
export type ConversationPage = Schema["ConversationPage"];
export type QuestionResult = Schema["QuestionResult"];
export type Graph = Schema["Graph"];
export type EntityPage = Schema["EntityPage"];
export type RelatedWorkPage = Schema["RelatedWorkPage"];
export type ImpactAnalysis = Schema["ImpactAnalysis"];
export type WebDAVConnector = Schema["WebDAVConnector"];
export type WebDAVConfiguration = Schema["WebDAVConfiguration"];
export type WebDAVRun = Schema["WebDAVRun"];
export type DocumentPage = Schema["DocumentPage"];
export type DocumentInventoryItem = Schema["DocumentInventoryItem"];
export type WorkspaceSummary = Schema["WorkspaceSummary"];
export type Issue = Schema["Issue"];
export type IssuePage = Schema["IssuePage"];
export type Review = Schema["Review"];
export type ReviewRequest = Schema["ReviewRequest"];
export type IssueFilters = NonNullable<operations["listIssues"]["parameters"]["query"]>;
export type ErrorCode = Schema["ErrorCode"];
export type IngestionFormat = Schema["IngestionFormat"];

export type RequestBody<T extends "searchSources" | "answerQuestion" | "analyzeImpact"> =
  operations[T]["requestBody"]["content"]["application/json"];

export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;
export const ID_PATTERN = /^[A-Za-z0-9_-]{1,128}$/;
export const CREDENTIAL_PATTERN = /^[\x21-\x7e]{1,4096}$/;

const formats: Readonly<Record<string, IngestionFormat>> = {
  md: "markdown",
  markdown: "markdown",
  txt: "text",
  json: "export_json",
  yaml: "backstage_yaml",
  yml: "backstage_yaml",
};

export function requiresSourceKey(format: IngestionFormat | undefined) {
  return format === "markdown" || format === "text";
}

export function uploadFormat(name: string): IngestionFormat | undefined {
  const dot = name.lastIndexOf(".");
  if (dot < 0) return;
  const extension = name.slice(dot + 1).toLowerCase();
  return Object.hasOwn(formats, extension) ? formats[extension] : undefined;
}
