# Aignite 2026 — Ecosystem research and differentiation

Research date: 17 November 2026. Team: Ashin and one teammate. Build window: 19 November–13 December 2026. Official documentation and upstream repositories were reviewed; no independent product benchmarking was conducted. Facts, limitations and proposals are distinguished below.

## Decision

The track already exists in parts across mature products. Enterprise search, knowledge graphs, cited answers and stale-content warnings are not individually novel. Focus the prototype on **evidence-backed change-impact investigation**: a proposed system change → affected business processes → supporting dependency paths → contradictory instructions → responsible owners.

This is a product-focus hypothesis, not proof of an uncontested market. Public documentation did not establish that no competitor offers this combination. The defensible hackathon claim is that your prototype demonstrates this workflow accurately on a reproducible dataset.

## Existing ecosystem

| Product/project | Relationship to your track | Verified approach | Lesson |
|---|---|---|---|
| Glean | Direct commercial competitor | Connectors normalize content, activity and permissions; the knowledge graph connects content, people and activity. Search and RAG use these signals. [S1–S3] | Connecting enterprise knowledge through a graph is established; study source metadata and permissions. |
| Microsoft 365 Copilot connectors | Direct commercial ecosystem | Synced connectors index external content, metadata and ACLs into Microsoft Graph; federated connectors retrieve live through MCP. [S5] | Keep ingestion and retrieval adapters separate; the prototype does not need both modes. |
| Atlassian Rovo / Teamwork Graph | Direct commercial competitor | Connected sources power Search, Chat and Agents, respecting external-app permissions and permission synchronization. [S7–S8] | Cross-tool discovery is established; expose connector status and scope. |
| Guru | Direct commercial competitor | Source verification, cited-answer inspection, feedback and expert routing; a configurable stale/conflicting-content audit template. [S9–S11] | Staleness and conflict detection alone are not a differentiator. Connect issues to operational consequences. |
| Onyx | Open-source/open-core alternative | Connector fetch, chunking, embedding and indexing, with ACL metadata and separate permission/group synchronization. [S12] | Useful reference or baseline; adopting the whole platform introduces integration work. |
| Microsoft GraphRAG | Retrieval library | Entity/relationship extraction, graph clustering and community summaries, with local, global, DRIFT and basic retrieval. [S14–S16] | Retrieval graphs are not automatically operational dependency models. |
| LightRAG | Retrieval framework | Graph and vector retrieval, multiple query modes, incremental updates and selective deletion. [S18–S19] | Candidate experiment; domain semantics, authorization and review workflow remain your responsibility. |
| Backstage Software Catalog | Adjacent developer platform | Source-controlled YAML describes software ownership, systems, API usage and dependencies. [S20–S21] | Borrow explicit ownership and typed relationship vocabulary. |
| DataHub | Adjacent data platform | Lineage ingestion, upstream/downstream impact views and manual/API lineage editing. [S22–S24] | Impact analysis exists for data assets. Extend a focused investigation into procedures and department workflows. |

## Documented limitations versus unknowns

These are scoped tradeoffs, not universal defects. A missing public description is not evidence of a missing feature.

| Finding | Evidence classification | Proposed response |
|---|---|---|
| Glean describes typical initial enterprise connector crawl/index windows of 3–14 days, depending on size and API limits. [S4] | Documented onboarding condition, not ordinary search latency | Small bounded dataset; checksums, incremental jobs and visible progress. |
| Microsoft warns that “everyone” access can overshare; the reviewed configuration page says changing this permission setting requires recreating the connection. [S6] | Documented configuration risk | Explicit source access scope; deny by default; validate restricted data before answer generation. |
| Rovo connector setup can need an administrator and user authentication to external apps. [S7] | Documented setup dependency | Uploads and fixture adapters; one real read-only connector only after core gates pass; clearly label exported fixtures. |
| Guru's conflict-auditor page says the template requires customization/testing rather than being an out-of-box solution. [S11] | Documented scope of this template | Implement a narrow review queue, not universal automatic contradiction resolution. |
| Onyx documents separate content/ACL/index synchronization and retention of the last ACL on failed sync. [S12] | Documented consistency behavior | Treat permission changes as invalidations; check authoritative access on each demo request. |
| GraphRAG global retrieval is resource-intensive. Standard GraphRAG is costlier than FastGraphRAG; the latter produces a noisier graph less suitable outside retrieval. [S15–S16] | Documented tradeoff | Targeted extraction and bounded traversal first; benchmark a larger framework later. |
| LightRAG describes default local stores as evaluation-scale; changing embedding models requires re-embedding and the reviewed README says it has no re-embedding tool. [S18] | Documented deployment/model constraint | Fix the embedding model early and retain a reproducible complete reindex path. |
| Backstage requires teams to maintain catalog metadata; its docs describe orphaned entities and duplicate-name handling. [S20, S25] | Documented maintenance requirements | Stable identity, alias resolution and explicit unknown owners. |
| DataHub warns that manual and automatic lineage can overwrite one another; incremental lineage can retain old edges. [S22] | Documented lifecycle tradeoff | Separate extracted assertions from reviewer decisions; retire superseded evidence. |
| DataHub documents impact-export limits and cache behavior that can display deleted/nonexistent entities. [S23] | Documented feature-specific scalability caveat | Filter inactive nodes and assertions; test deletion across every surface. |
| Comprehensive process simulations, contradiction precision and all graph-permission behavior across every commercial product were not established. | Unknown | Describe your measured capabilities rather than asserting competitors cannot do them. |

## What to build

Combine permission-aware search, catalog-style typed ownership, lineage-style traversal and knowledge verification in one narrow investigation. The useful interaction is clicking an affected process and seeing the source-supported path explaining why it may be affected. A graph visualization alone is not the product.

Entities: `System`, `Process`, `Team`, `Person`, `Project`, `Document`.

Relationships: `DEPENDS_ON`, `USES`, `OWNED_BY`, `DOCUMENTED_BY`, `PART_OF`. Keep `MENTIONS` separate: co-occurrence in text does not establish dependency.

Each assertion needs source document/version, chunk/span, supporting text, extraction time, effective dates when known, extraction method and review status. An LLM confidence score is a heuristic, not a calibrated probability.

For `A DEPENDS_ON B`, changing B means investigating A. Traverse reverse dependency edges to find dependents. Label results **potentially affected**, distinguish direct/indirect paths, retain cycle information and stop revisiting nodes. Reachability does not prove failure and should not be presented as causal simulation.

## A concrete demonstration

Use a synthetic company with engineering, support and finance. Create 40–60 short technical documents, tickets and procedures, clearly labeled fictional. Proposed change: retire an old billing API authentication method.

1. Retrieve the current design with versioned citations.
2. Trace `refund workflow → billing service → authentication endpoint`, and a separate reconciliation path.
3. Surface the support runbook still instructing employees to use the retired method.
4. Present both source passages and distinguish explicit supersession from simultaneously applicable conflicting instructions.
5. Identify the support/finance owners and procedures requiring review.
6. Switch to a restricted user. Inaccessible evidence must not leak through text, graph edges, titles, counts or explanations.
7. Replace a source version; show old assertions becoming inactive and changed answers after reprocessing.

The demonstration succeeds when a judge can see an affected process, its evidence and its owner in a short flow. It does not need dozens of connectors.

## Engineering gaps and manageable responses

| Problem | MVP response | Validation |
|---|---|---|
| Ambiguous entities | Canonical entity table, aliases and unresolved-item review | Rename a service; test two services with the same short name |
| False dependency extraction | Constrained relation types and mandatory evidence; review consequential edges | Human-label held-out edges; report precision and recall separately |
| Conflicting instructions | Compare claims about the same subject, property, environment and effective period | Include real conflicts, old versions and harmless differences |
| Unsupported answers | Retrieve accessible sources first; claim-level citations and abstention | Answerable, unanswerable and permission-restricted questions |
| Stale graphs | Versioned assertions and invalidation of old source contributions | Update/delete a source and check search, graph and impact output |
| Unbounded implementation | Uploads and fixture adapters; optional live connector after core gates | Reproduce clean install and ingestion; measure time/cost |
| Misleading confidence | Separate extracted, reviewed and contradicted assertions | Display uncertainty and source support for every impact path |

These are proposed mechanisms and tests, not achieved results. Your submission should report actual test outcomes and known failures.

## Reuse and license considerations

GraphRAG and LightRAG repositories display MIT licensing. Onyx distinguishes MIT-covered code from `ee` directories under an Enterprise License. [S13, S17–S18] Do not assume every advertised Onyx capability is MIT-covered.

Pin the exact release/commit, retain required notices, inspect copied directories and transitive dependencies, and check hackathon reuse rules. This research does not establish licenses for every connector, model or dataset. Product documentation is architectural evidence, not permission to copy proprietary implementations.

Recommendation: build a small domain-specific application with standard parsing/retrieval/database components. Evaluate at most one graph-retrieval framework behind an adapter after the baseline works. Forking a mature product is reasonable only if the team already understands it and can isolate changes.

## Suggested progression

1. Freeze the billing-change scenario and expected evidence paths.
2. Agree source, assertion, permission and version contracts before parallel implementation.
3. Establish ordinary search and cited QA as a baseline.
4. Add dependency extraction plus deterministic traversal; compare multi-hop answers with the baseline.
5. Add candidate conflict review and measure false positives.
6. Reserve the final week for integration, permission/deletion checks and demonstration reliability.

Avoid unsupported claims of novelty, autonomous remediation, enterprise scale or connector breadth. A focused investigation with inspectable evidence is a credible result for two people in this build window.

## Sources

All accessed 17 November 2026. Official docs and upstream repositories; no independent hands-on evaluations.

- S1: [Glean Knowledge Graph](https://docs.glean.com/security/knowledge-graph)
- S2: [Glean connector architecture](https://docs.glean.com/connectors/connectors-power-glean)
- S3: [How Glean accesses information](https://docs.glean.com/user-guide/assistant/how-glean-accesses-info)
- S4: [Glean crawling and indexing](https://docs.glean.com/get-started/learn/crawling-and-learning)
- S5: [Microsoft Copilot connectors overview](https://learn.microsoft.com/microsoft-365/copilot/connectors/overview)
- S6: [Microsoft connector access permissions](https://learn.microsoft.com/en-us/microsoft-365/copilot/connectors/manage-access-permissions)
- S7: [Atlassian connector administration](https://support.atlassian.com/organization-administration/docs/manage-your-teamwork-graph-connectors/)
- S8: [Atlassian permission synchronization](https://support.atlassian.com/organization-administration/docs/how-connector-permissions-are-kept-in-sync/)
- S9: [Guru AI Agent Center](https://help.getguru.com/docs/training-guru-ai-agent-center)
- S10: [Guru verification](https://help.getguru.com/docs/verifying-and-unverifying-cards)
- S11: [Guru stale/conflicting-content template](https://help.getguru.com/docs/find-stale-and-conflicting-content)
- S12: [Onyx architecture](https://github.com/onyx-dot-app/onyx/blob/main/.agents/feature-map/ARCHITECTURE.md)
- S13: [Onyx license](https://github.com/onyx-dot-app/onyx/blob/main/LICENSE)
- S14: [GraphRAG overview](https://microsoft.github.io/graphrag/)
- S15: [GraphRAG query overview](https://microsoft.github.io/graphrag/query/overview/)
- S16: [GraphRAG indexing methods](https://github.com/microsoft/graphrag/blob/main/docs/index/methods.md)
- S17: [GraphRAG repository](https://github.com/microsoft/graphrag)
- S18: [LightRAG repository and README](https://github.com/HKUDS/LightRAG)
- S19: [LightRAG core programming/deletion](https://github.com/HKUDS/LightRAG/blob/main/docs/ProgramingWithCore.md)
- S20: [Backstage Software Catalog](https://backstage.io/docs/features/software-catalog/)
- S21: [Backstage descriptor format](https://github.com/backstage/backstage/blob/master/docs/features/software-catalog/descriptor-format.md)
- S22: [DataHub lineage](https://docs.datahub.com/docs/features/feature-guides/lineage/)
- S23: [DataHub impact analysis](https://docs.datahub.com/docs/act-on-metadata/impact-analysis)
- S24: [DataHub impact reports](https://support.datahub.com/hc/en-us/articles/50281784462363-Generating-Impact-Analysis-and-Lineage-Reports)
- S25: [Backstage catalog configuration](https://backstage.io/docs/features/software-catalog/configuration/)
