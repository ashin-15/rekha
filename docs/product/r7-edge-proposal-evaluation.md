# R7 reviewed edge proposals development evaluation

The revised local candidate proposed one new supported dependency with
two independent sources. The browser verified that reviewed support can
enter impact analysis and that replacing or deleting evidence removes its
contribution. The first configuration returned empty output on all six sources.

The comparison uses the [six frozen Markdown sources and labels](../../fixtures/r7/README.md)
and OpenAPI `0.1.0`. The labels were authored before model execution and grade
exact evidence text, endpoint direction, relation, and environment. The two
Fern Console documents label one unique edge with two independent supports.
The direction test labels a second novel edge. Negation and hypothetical
language label no currently supported edge. The pilot uses only development
sources. Reserved data stayed outside the pilot.

## First candidate run

The baseline used `b49b460` and migration 009. The first runnable R7
backend used the same frozen inputs and migration 010. Both ran PostgreSQL
18.7, Next.js 16.4.6 in production mode, the Chromium-based Brave
158.1.100.58, and Playwright 1.65.2. The local provider was Ollama 0.40.16 with `qwen2.5:3b`
model digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`.
Both modes used lexical retrieval.

| Metric | Deterministic baseline | First model-backed run |
| --- | ---: | ---: |
| Eligible documents | 6 | 6 |
| Existing deterministic control edges | 1 | 1 |
| Supported new proposals | 0 | 0 of 3 labeled supports |
| Supported unique new edges | 0 | 0 of 2 labeled edges |
| False visible proposals | 0 | 0 |
| Median worker invocation wall time | 415 ms | 1,618 ms |
| Provider calls | 0 | 6 |
| Provider-reported prompt tokens | 0 | 1,254 total |
| Provider-reported generated tokens | 0 | 48 total |
| Scripted review submissions | 0 | 0 |

All six provider requests succeeded. Each generated eight tokens and parsed
as an empty list. The observed false count gives no evidence of precision
because no actual proposals were graded. The worker invocation measurement
starts immediately before launching `python -m p03.worker --once` and ends
at process exit. It includes Python launch, ingestion, candidate extraction
when enabled, and database work. It is a six-document loopback observation.

| File | Deterministic worker | Candidate worker | Provider call | Prompt tokens | Generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01-baseline | 365 ms | 3,975 ms | 3,592 ms | 203 | 8 |
| 02-duplicate-a | 415 ms | 1,618 ms | 1,177 ms | 208 | 8 |
| 03-duplicate-b | 314 ms | 1,570 ms | 1,155 ms | 208 | 8 |
| 04-direction | 416 ms | 1,618 ms | 1,107 ms | 208 | 8 |
| 05-negation | 415 ms | 1,669 ms | 1,022 ms | 212 | 8 |
| 06-hypothetical | 465 ms | 1,569 ms | 1,164 ms | 215 | 8 |

The deterministic browser run passed. The candidate browser verified that
the existing control still traversed, but the acceptance scenario stopped
when two separately reviewable, supported proposals were missing. It
recorded provider telemetry and results before stopping. Reviewer effort in
this evaluation counts scripted citation inspections and review submissions.
The run measured no human review duration.

## Revised candidate and browser result

Backend revision `0758db7` clarified the structured response prompt using
separate synthetic probes. The browser run used a runtime snapshot that
matched the committed Python and SQL files, the same model digest, and the
same frozen six-source development corpus on a new disposable database.

| Metric | Revised candidate |
| --- | ---: |
| Eligible sources and successful sample calls | 6 |
| Raw parsed predictions | 5 |
| Filtered structural predictions | 2 |
| Deterministic duplicate suppressed | 1 |
| Supported visible proposals | 2 of 3 labeled novel supports |
| Supported unique new edges | 1 of 2 labeled novel edges |
| False visible proposals | 0 of 2 reviewed rows |
| Median worker invocation wall time | 4,099 ms |
| Provider-reported prompt tokens | 1,566 total |
| Provider-reported generated tokens | 253 total |

The two Fern Console sources support the same directed dependency. The
direction-positive case produced a filtered prediction, so this model run
did not recover that labeled edge. The hypothetical case produced a
filtered prediction, and the negation case produced none. The report
counts structurally filtered items separately from false visible proposals.

| File | Worker invocation | Provider call | Prompt tokens | Generated tokens |
| --- | ---: | ---: | ---: | ---: |
| 01-baseline | 3,975 ms | 3,535 ms | 255 | 44 |
| 02-duplicate-a | 4,125 ms | 3,465 ms | 260 | 48 |
| 03-duplicate-b | 4,073 ms | 3,478 ms | 260 | 48 |
| 04-direction | 4,476 ms | 3,916 ms | 260 | 50 |
| 05-negation | 1,869 ms | 1,361 ms | 264 | 8 |
| 06-hypothetical | 4,926 ms | 4,458 ms | 267 | 55 |

After checking that open proposals created no impact path, the browser
independently accepted the two exact supports through Findings. The first
acceptance enabled a path with one citation, and the second added the
other citation. Support could open only its current granted passage.
Revocation removed that Support path and masked its citation. A replacement
removed the first support for Engineering, and the browser still opened
the second citation. Deleting the final supporting source removed the path.
Reimporting that source produced a fresh review, whose rejection kept the
path absent.

The scripted reviewer opened three exact review citations and submitted
two accepts and one rejection. The last review used reimported evidence
after the six-source measurement. These are workflow action counts.
Human review duration, precision beyond this development sample, and
performance at production scale remain unmeasured.

[Reproduction commands](../../tests/e2e/README.md#r7-reviewed-edge-proposal-browser-acceptance) ·
[R8 qualification targets](r8-ranking-evaluation.md#qualification-targets)
