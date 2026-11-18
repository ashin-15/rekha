# MVP requirements

| ID | Requirement | Acceptance |
| --- | --- | --- |
| F1 | Ingest Markdown/text and structured JSON ticket/message exports with visible job status. | Import both formats. Show preserved origin/version metadata and understandable per-source rejection. Identical retries create no duplicate chunks or assertions. Label exports as imports. |
| F2 | Search authorized material and answer with claim-level citations. | Search returns ranked snippets; open a citation to its immutable source version and locator. An unsupported question returns explicit abstention. Verify 10 smoke questions for G1. |
| F3 | Inspect typed dependencies with evidence and review state. | Every displayed relationship resolves to an authorized passage supporting its direction and type. Ambiguous aliases stay unresolved; retired and rejected evidence is excluded. |
| F4 | Trace possible impact and relevant owners from a hypothetical change. | Three fixture changes produce expected paths. In `A depends_on B`, a change to B surfaces A. Cycles terminate, limits are visible, and owner claims have evidence. |
| F5 | Review candidate documentation conflicts and freshness. | Show both passages for scoped conflicts. Distinguish active conflicts from environment/time differences, supersession and overdue review. Record human review decisions. |
| F6 | Demonstrate two synthetic personas and source lifecycle. | Direct API and browser checks find zero leakage through text, metadata, counts, traversals or caches. Revocation and deletion hide affected evidence. Failed reindex preserves the prior working version. |
| F7 | Deliver reproducible evaluation and demo. | Seed one synthetic company, publish denominators and limitations, compare retrieval-only and graph-assisted results on matched cases, and rehearse the real journey twice. |

## Non-functional requirements

- Authorize before retrieval, model context and traversal. Check evidence again
  on output. Validate untrusted inputs and bound upload, job and query work.
- Record provenance, stage, request/job ID, model and prompt version, retry
  count, latency and tokens where applicable. Keep private content out of logs.
- Use durable retryable jobs and transactional activation; test restart,
  deduplication, permission changes and cleanup deterministically.
- Keep evidence, errors and controls keyboard-accessible. Provide a usable
  list fallback when the graph layout is unsuitable.
- [Roadmap gates](ROADMAP.md#evaluation-gates) define planned thresholds and
  release blockers. Any recorded fallback needs a visible label.

## Exclusions

Production SSO, broad enterprise connector coverage, arbitrary OCR,
fine-tuning, autonomous remediation, automated source editing, organization-wide
summaries, unbounded traversal and causal outage prediction are excluded.
Text-bearing PDF, one read-only live connector, streaming, impact exports and
polished layouts are optional after core gates. Reject unsupported uploads
explicitly. Reachability represents possible exposure from available evidence.
