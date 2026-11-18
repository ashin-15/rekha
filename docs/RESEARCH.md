# Research summary

The reports were prepared on November 17, 2026. The user moved the originals
from `~/Documents/Codex/2026-11-17/new-chat-5/aignite-research/` to this workspace.
The archived copies preserve their contents and attribution.

- [Research summary and reconciled decisions](research/README.md)
- [Ownership and Git sources](research/01-team-ownership.md)
- [Ecosystem findings and all 25 source links](research/02-ecosystem.md#sources)
- [Architecture and evidence register](research/03-architecture.md#evidence-register)
- [Roadmap, gates and evaluation references](research/04-roadmap.md#references)

## Documented findings

- Glean uses an enterprise knowledge graph; the report documents a typical
  initial crawl/index window of 3–14 days under its stated conditions.
  [Graph](https://docs.glean.com/security/knowledge-graph) · [Indexing](https://docs.glean.com/get-started/learn/crawling-and-learning)
- Microsoft supports synced and federated connectors and documents oversharing
  risk from broad access settings. Rovo setup can require administrators and
  external app authentication. [Microsoft overview](https://learn.microsoft.com/microsoft-365/copilot/connectors/overview) · [Microsoft permissions](https://learn.microsoft.com/en-us/microsoft-365/copilot/connectors/manage-access-permissions) · [Rovo setup](https://support.atlassian.com/organization-administration/docs/manage-your-teamwork-graph-connectors/)
- Guru offers source verification and a stale/conflicting-content audit
  template that calls for customization and testing.
  [Verification](https://help.getguru.com/docs/verifying-and-unverifying-cards) · [Audit template](https://help.getguru.com/docs/find-stale-and-conflicting-content)
- Onyx documents separate ACL sync and last-ACL retention on sync failure.
  GraphRAG has indexing cost/quality tradeoffs. LightRAG documents
  evaluation-scale local stores and re-embedding constraints.
  [Onyx](https://github.com/onyx-dot-app/onyx/blob/main/.agents/feature-map/ARCHITECTURE.md) · [GraphRAG](https://github.com/microsoft/graphrag/blob/main/docs/index/methods.md) · [LightRAG](https://github.com/HKUDS/LightRAG)
- Backstage models ownership and relationships in maintained catalog metadata.
  DataHub demonstrates impact analysis in data lineage and documents
  lifecycle caveats with incremental and manually edited lineage.
  [Backstage](https://backstage.io/docs/features/software-catalog/descriptor-format/) · [DataHub lineage](https://docs.datahub.com/docs/features/feature-guides/lineage/) · [DataHub impact](https://docs.datahub.com/docs/act-on-metadata/impact-analysis)

These are documented conditions from the research review. Independent
benchmarks and comprehensive competitor capability checks are unavailable.
The project hypothesis is that one reproducible flow connecting proposed
change, source-backed paths, conflicting instructions and responsible owners
makes a useful demonstration. Claims about comparative advantage require
evidence. Check licenses and organizer rules before reusing code or data.
