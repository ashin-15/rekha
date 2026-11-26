# Synthetic fixtures

- [Markdown smoke fixtures](#markdown-smoke-fixtures) provide four files for
  manual upload, search, citation, and replacement checks.
- [Company test data](company-data/README.md) provides preliminary attributed
  sources from two synthetic company datasets; live verification remains open.
- [Kubernetes change demo](../docs/demo/kubernetes-data.md) provides five
  uploadable documents with attributed public facts and fictional policies.
- [P02a source passages](p02a/) provide the starting Auth migration story.
- [P02 corpus manifest](p02/manifest.json) indexes source versions, grants,
  evidence spans, entities, relationships, and claims for OpenAPI 0.1.0.
- [Development cases](p02/gold/development.json) and the refreshed
  `p02/gold/holdout-v2.json` contain the G4 evaluation labels. The
  [original holdout](p02/gold/holdout.json) remains available for regression.
  Keep reserved cases out of retrieval, prompts, mocks, and tuning.
- [Deterministic checks](p02/checks.json) identify the development-only G1
  smoke subset and the graph and source lifecycle scenarios.
- The [P02 evaluation guide](../docs/product/p02-evaluation.md) documents the
  seed order, split, grading rules, and verification commands.

## Markdown smoke fixtures

These fictional Harbor Dispatch documents are standalone uploads. The P02
seed and evaluation manifests are unchanged.

| File | Source key | Content |
| --- | --- | --- |
| [Routing policy](markdown-smoke/harbor-routing-v1.md) | `harbor-routing` | Nested headings, lists, and a routing table |
| [Operations runbook](markdown-smoke/harbor-runbook.md) | `harbor-runbook` | Relative link, blockquote, task list, and fenced JSON |
| [Incident review](markdown-smoke/harbor-incident.md) | `harbor-incident` | Front matter, a timeline, and UTF-8 text |
| [Revised routing policy](markdown-smoke/harbor-routing-v2.md) | `harbor-routing` | A changed threshold for the source replacement check |

In a live test workspace, upload the first three files from **Sources** as
Markdown with the listed source keys. Wait for indexing to finish before
trying these checks in **Query**.

1. Search for `lagoon-replay` and open the runbook citation. The excerpt should
   show that Operations runs the replay after pausing dispatch.
2. Ask “How many minutes of delay trigger the overflow queue for priority
   shipments?” The original routing policy says **12 minutes**.
3. Upload the revised policy with the same `harbor-routing` key. After
   indexing, repeat the question. The active policy says **18 minutes**.

Mock mode can exercise the upload UI. Live mode is required to query the
uploaded content.
