# R7 reviewed model edge proposals

R7 runs an optional local Ollama extractor alongside the deterministic
baseline under OpenAPI `0.1.0`. Use an isolated disposable database containing
only approved synthetic data. The worker sends approved active source text to
the configured local model. Keep the Ollama process offline and use a
provisioned local model tag. This pilot accepts a literal IPv4 loopback URL
with an explicit port.

Stop workers, apply migration 010, then restart the API and worker. Enable
the pilot in the worker environment only.

```sh
cd services/api
uv run --locked python -m p03.db
export AIGNITE_EDGE_PROPOSALS_ENABLED=true
export AIGNITE_EDGE_PROPOSALS_OLLAMA_URL=http://127.0.0.1:11436
export AIGNITE_EDGE_PROPOSALS_MODEL=qwen2.5:3b
uv run --locked python -m p03.worker
```

With opt-in unset, the worker does not claim proposal jobs or call Ollama.
Previously accepted assertions still follow normal active-version and grant
rules. To remove one accepted source from operation, update its source or
remove the corresponding grant. The established review API records one
decision per finding.

## Eligible sources and worker lifecycle

The worker discovers active indexed Markdown and text versions in the demo
workspace with canonical text up to 6,000 characters. It records one durable
proposal job per version and checks that the version is still active and
granted before calling the provider and again before saving results. A grant
change on an already processed version does not rerun extraction. Output
from an in-flight call is discarded if the version or all grants disappear
before publication.

Normal indexing and deletion commit before proposal processing. A worker
running continuously services proposals when the normal job queue is idle.
`--once` can service one normal job and one proposal job. A poll claims
a 60-second fenced lease and commits before calling the provider. Failed
attempts retry with backoff, up to three claims. The first enabled worker pins the model tag in the database schema. An
enabled worker with a different tag exits and reports how to resume. Restore
the original tag after a restart so pending work can resume. Measure another
model on a new disposable schema.

## Review

The model proposes at most eight relations of supported types. The worker
checks exact unique sentence spans, typed and grounded endpoint names,
explicit environment agreement, and obvious negative or tentative wording.
It suppresses repeated predictions and conflicts with an assertion already
using the same span and relation. Conflicting predictions for the same span
and relation are counted as invalid and deferred because the current schema
allows one assertion for that pair. They cannot enter traversal or be accepted
through an unrelated issue. It records `open` proposals. Two systems
can be mentioned in either order. The review message identifies the
proposed consumer and provider so reviewers can check the semantic direction
and meaning against the citation. The validator cannot establish that a
grammatically grounded quote supports a proposed relationship.

Open model proposals are visible only through permission-scoped findings.
They contribute no graph edges, related-work roots, impact paths, or
graph-assisted context. A reviewer opens a cited passage, checks the exact
relationship and scope, then accepts or rejects the specific support.
Support has read-only access to findings from granted sources. Evidence
on two documents needs two review decisions, even when both support the
same edge. The graph uses accepted, active, granted supports and merges
them by edge identity. Source replacement, deletion, or permission loss
removes affected support from the caller's graph. A newly indexed
replacement with a model proposal requires its own review.

## Metrics

Run with the same database settings from `services/api`.

```sh
uv run --locked python -m p06.proposals --metrics
```

The operator-only JSON reports the eligible active source count, active
review counts, per-version job state, claim attempts, proposal totals,
invalid predictions, duplicates, and inserted assertions. Completed
attempts report elapsed wall time and Ollama's `prompt_eval_count` and
`eval_count` when returned. The report separates returned usage, completed attempts without usage, and
expired or interrupted claims. An interrupted claim may have reached the
provider. Its token expenditure is unknown. Physical source deletion removes
its queue metrics. Capture metrics for the chosen development sample
before teardown and record review effort separately.
[Ollama Chat API](https://docs.ollama.com/api/chat)

The measured local acceptance run is recorded in the product verification
report. Automated backend coverage uses a controlled loopback provider to
force replay, stale leases, and grant changes during inference.
[Backend test guide](../../services/api/tests/README.md#reviewed-model-edge-proposals)
