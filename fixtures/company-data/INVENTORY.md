# Company test data inventory

Status: **preliminary upload files prepared; relationship review and live
import verification remain open**. The two
datasets describe separate fictional companies and must not be joined as if
their entities were the same. This inventory is preparation for the approved
100–200-record collection, not a claim that either dataset is fully covered.

## Sources and revisions

| Dataset | Pinned source | License | Candidate selection |
| --- | --- | --- | --- |
| EnterpriseRAG-Bench | [Dataset v1.0.0](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/releases/tag/v1.0.0); [repository revision d36685e273713975ee20299bbf1ab64165575b3c](https://github.com/onyx-dot-app/EnterpriseRAG-Bench/tree/d36685e273713975ee20299bbf1ab64165575b3c) | [MIT dataset card](https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench) | 60–120 records across connected projects |
| Solstice Synthetic Enterprise Operations Pack sample | [revision 7bfaa7560c89f2c7f89b893401092d74a1da0c92](https://huggingface.co/datasets/solsticestudioai/synthetic-enterprise-ops-pack-sample/tree/7bfaa7560c89f2c7f89b893401092d74a1da0c92) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); attribute Solstice AI Studio, link the license, and indicate adaptations | 40–80 records from linked rows, with every available table represented |

The EnterpriseRAG repository revision identifies the reviewed documentation;
the dataset itself is the separately versioned v1.0.0 release. Record exact
archive names, checksums and document IDs after the actual selection. Retain
the applicable MIT notice with any redistributed material.

## Coverage inventory

EnterpriseRAG-Bench documents nine source types: `slack`, `gmail`, `linear`,
`google_drive`, `hubspot`, `fireflies`, `github`, `jira`, and `confluence`.
The [paper](https://arxiv.org/html/2605.05253) describes project-grounded
documents and notes that high-volume cross-references are shallow. Select
coherent project evidence, with at least one record from every available type.

The [Solstice dataset card](https://huggingface.co/datasets/solsticestudioai/synthetic-enterprise-ops-pack-sample/blob/7bfaa7560c89f2c7f89b893401092d74a1da0c92/README.md)
lists these 32 tables:

`accounts`, `account_health_daily`, `channel_memberships`, `code_files`,
`commits`, `crm_activities`, `dashboard_suggestions`, `deployments`,
`documents`, `document_links`, `employees`, `epics`, `incidents`, `meetings`,
`meeting_attendees`, `metric_definitions`, `opportunities`, `postmortems`,
`projects`, `pull_requests`, `renewals`, `repositories`, `services`,
`slack_channels`, `slack_messages`, `slack_threads`, `support_tickets`,
`tasks`, `task_comments`, `task_status_history`, `teams`, and
`thread_participants`.

All 32 listed CSV files exist and contain rows in a local checkout of the
pinned Solstice revision. A promising connected selection starts with incident
`INC001`: its row names service `S001`, deployment `DEP001`, and account
`A001`. Other inspected rows link `S001` to repository `R001`, runbook
`DOC-RUN-S001` and team `T001`; `DEP001` to pull request `PR001`; `PR001` to
`TASK001`; and `TASK001` to project `P001` and ticket `TKT001`. Thread `TH001`
links the incident, task, account and ticket; postmortem `PM001` links the
incident and document `DOC002`. The source rows confirm those ID links, but
the broader selected graph has not been reviewed. In particular, `INC001`
opens before the linked deployment's recorded time, so do not present the
deployment as a verified chronological cause without resolving that mismatch.

The EnterpriseRAG Hugging Face listing currently exposes the document corpus
as a single 1,409,893,131-byte Parquet file. The v1.0.0 release also offers
per-source archives. Nine smaller archives were inspected and hashed;
[enterprise-candidates.json](enterprise-candidates.json) lists seven actual
document IDs per source type. These are preliminary filename-based topical
matches, **not** verified project links. The reviewed repository revision is
not itself proof that its contents match the release.

[solstice-candidates.json](solstice-candidates.json) lists the first two rows
of each of the 32 pinned tables, recording identifiers and canonical row
hashes. These rows provide an initial coverage audit, not a reviewed graph or
an assertion that their links resolve within the candidate set. The
[manifest](manifest.json) maps 135 prepared sources to originals, including
eight additional Solstice rows selected to improve the `INC001` incident chain. The files in
`upload/` are derived from those candidates, with tickets and messages grouped
into a JSON export and other records kept as individual text documents.

## Outstanding work

Review and revise the candidates for linked scenarios, record their evidence
and unresolved references, and verify the prepared set in a live workspace.
No dependency has yet been verified end to end through the application. The
candidate inventory was committed and pushed before preparation began.
