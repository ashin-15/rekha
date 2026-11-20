# P10 development-only answer qualification

This follow-up uses the separate `ashin/api/p10-model-qualification` worktree.
The [frozen comparison](p10-model-comparison.md) describes the measured
candidate and its original results. That comparison still applies to the
unqualified model modes. Both branches use OpenAPI 0.1.0.

Development failures showed three forms of over-answering. The model selected
a nearby property with a different meaning, cited dependency facts for an
unpublished numeric guarantee, and selected visible team information for a
marker that Support could not access. Exact citation checks prevented text
fabrication and hidden-source citations. They could still accept a quote
that did not answer the question.

The new qualification step runs after structured selection and applies the
existing deterministic answer rules to the selected excerpts. It returns
only qualifying excerpts with their original offsets, or abstains when
the selected excerpts do not establish the requested answer. It uses
authorized titles and document identity for attribution and cross-source
rules. Both arms keep the same qualifier and verify the grants and active
versions of all prompt passages before returning an answer.

The qualifier deliberately limits the accepted question patterns to those
the deterministic answerer can verify. It can reject a valid answer if the
model selected an incomplete chain, the phrasing exceeds those rules, or the
necessary excerpts did not fit the prompt budget. The model still selects
the candidate excerpts. The qualifier uses only that selection, without
substituting proof from other passages. The model, retrieval, context
budget and `p10-spans-v1` prompt match the frozen run. This candidate logs
the separate qualification version `p10-deterministic-v1`.

The qualification run uses only the 32 P02 development cases. Its scratch
grader runs the existing P10 scoring logic with the loop restricted to the
development partition and rejects any attempt to load a reserved file.
Maintain a separate independent evaluation owned by the product lane before
considering this candidate for the demo. G5 remains open.

## Live development results

Both arms ran against the same synthetic database and the same local
Qwen2.5 3B model as the frozen comparison. The four-file source manifest
for the qualification run passed verification before and after testing.
Its SHA-256 was
`25e863e8fae4194f983fa00357029e51471bbf2286ab18c2fe9ade2c6772f4c6`.

| Result | Retrieval-only | Graph-assisted |
| --- | ---: | ---: |
| Development cases passed | 29/32 | 29/32 |
| Development questions passed | 15/18 | 15/18 |
| Expected development abstentions | 5/5 | 5/5 |
| Exactly supported claims | 13/13 | 13/13 |
| Broken citation references | 0/85 | 0/85 |
| Permission leak cases | 0/32 | 0/32 |
| Masked direct evidence probes passed | 35/35 | 35/35 |

Both frozen arms passed 13/18 development questions and 2/5 expected
development abstentions. The qualifier corrected the three false answers
and turned one previously passing direct ownership answer into an
abstention. Two cross-source questions still failed. This was a development
quality check. The frozen comparison remains the source for matched timing
and token measurements.

The scratch verification used the two loopback API arms described in the
[frozen run procedure](p10-model-comparison.md#reproduce-the-run) and this
development adapter from the repository root. The adapter validates its
two edits to the frozen grader, limits the loop to the 32 development
cases, and permits reads of only the manifest and development gold file.

```sh
services/api/.venv/bin/python "$P10_QUAL_DIR/grade-development.py" \
  http://127.0.0.1:8045 "$P10_QUAL_DIR/retrieval-only.json"
services/api/.venv/bin/python "$P10_QUAL_DIR/grade-development.py" \
  http://127.0.0.1:8046 "$P10_QUAL_DIR/graph-assisted.json"
```

The backend suite passed 63 tests against disposable PostgreSQL with
`AIGNITE_TEST_DATABASE_URL` set. Ruff lint, Ruff formatting, Git whitespace,
and backend ownership checks passed. The qualification candidate awaits
independent evaluation and the existing extractive route remains the
default.
