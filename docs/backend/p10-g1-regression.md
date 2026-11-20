# P10 model answering G1 regression

The backend worktree `ashin/api/p10-g1-regression` starts from refreshed
`5719a37` with the measured qualification source copied in. The
[frozen comparison](p10-model-comparison.md) and
[qualification report](p10-model-qualification.md) describe earlier
candidates. This change uses OpenAPI 0.1.0 and development fixtures only.

## Diagnosis

The measured retrieval-only qualifier reproduced 8/10 in the unchanged
P05 Chromium runner. The ownership and Auth cutover questions both returned
`insufficient_evidence`. Two independent PostgreSQL seeds with the same P02
source bytes showed the following behavior.

| Development case | Context and selection | Qualifier |
| --- | --- | --- |
| P02-D03, invoice lookup runbook owner | The correct owner line was in the prompt, and the model selected it along with a matching owner tag from a different document. The second selected document changed across seeds. | Qualifying the isolated tag lost the runbook subject and production scope found in its containing passage. Even a selection containing the correct tag alone could not qualify. |
| P02-X01, Auth cutover and invoice visibility | The three required spans fit the prompt in both seeds and modes. Retrieval-only selected an incomplete chain on one seed and the complete chain on the other. Graph-assisted selected an incomplete chain in both traces. Equal retrieval scores were resolved by generated IDs, which shifted the order of the same spans. | The three unique spans qualified together. The graph arm also admitted the dependency assertion as a separate excerpt with the same version and offsets as the lexical excerpt. Qualifying the entire undeduplicated graph context treated that repeated span as a second proof. |

## Fix

The model retrieval path uses source identity and offsets to break equal
scores, then deduplicates excerpt spans by source version and absolute
offsets before packing. The owner tag uses its containing authorized
passage for attribution. Only the selected tag can become an answer claim.

For these proof shapes, a complete chain or a scoped document owner is sent
as one evidence group. The provider returns a strict boolean decision for
the complete group. An earlier group prompt still asked for excerpt IDs,
and both browser runs failed on its invalid cutover selection. A false
decision abstains. The API still requires valid model output, independently
qualifies the selected evidence, and rechecks access and active versions
before emitting exact claims. Graph expansion happens before grouping, so
either mode can form a group only from the passages it independently
retrieved. Other answers continue to use individual excerpt selection.
The experiment logs `p10-proof-decision-v3` and `p10-deterministic-v2`.
The `graph_passages` metric counts graph candidates admitted during
packing before any proof grouping.

The two target proofs produced identical model input across the two
independent trace seeds. Document ownership produced a single exact claim,
and the cutover group contained three ordered claims. Unit-level provider
doubles exercise both acceptance and rejection in each mode. The live
browser and provider measurements below use the model itself.

## Verification

Each mode booted a separate disposable PostgreSQL database and imported
56 source versions and 38 Support grants. The unchanged live Chromium
runner passed 10/10 in each mode, opened 10 search citations and 11 answer
citations per run, and verified identical restricted and unknown citation
errors. Both modes also passed 5/5 strict development abstentions over HTTP.
Support correctly abstained on the cutover question because it cannot see
the complete chain.

Real Qwen2.5 3B inference accepted both proof groups in both browser runs.
Ollama reported 218 input and seven output tokens for the ownership proof,
and 226 input and six output tokens for the cutover proof, in each mode.
These are smoke measurements. The frozen comparison documents the earlier
matched performance run.

From the repository root, the browser commands were:

```sh
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py live --base http://127.0.0.1:18715
uv run --isolated --no-project --with playwright==1.65.2 python tests/e2e/p05_workspace.py live --base http://127.0.0.1:18716
```

The first origin used retrieval-only. The second used graph-assisted. Both
used a live API, worker and model with the
[development seed procedure](../../tests/e2e/README.md#live-g1). The additional
negative check posted the five development questions expected to abstain
and repeated the incomplete-chain query with the Support credential.

From `services/api`, `python -m pytest -q` passed all 68 tests with
`AIGNITE_TEST_DATABASE_URL` set. Ruff lint and format checks passed. The
contract validator passed 47 OpenAPI 0.1.0 examples. Git whitespace and
backend ownership checks passed. The runtime archive covers the four
changed Python runtime paths. The SHA-256 of its file checksum manifest is
`83715954072d95418cb450f6d3c1707d272510da0ab628d8d85a73bbe42cd67c`.

The recommended candidate for independent evaluation is retrieval-only.
Reserved evaluation and G5 closure remain with the product handoff.
