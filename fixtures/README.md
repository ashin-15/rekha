# Synthetic fixtures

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
