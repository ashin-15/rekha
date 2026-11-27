# Sample datasets for testing the application

These synthetic samples are for testing the application. Choose **one** of
the following separate fictional companies:

- [EnterpriseRAG sample](enterprise-rag/): 43 upload files, 63 source records.
- [Solstice sample](solstice/): 66 upload files, 72 source records.

The files are included in the project checkout. To test an import, start the
live app with a disposable workspace using the [live setup](../../tests/e2e/README.md#live-g1).
In **Knowledge Hub**, use the source file picker to select the files inside
one folder (select multiple files or use Ctrl+A), then choose **Import
sources**. Wait for every file to finish indexing. Nothing is imported when
the application starts. Use a separate disposable workspace for the other
dataset so the fictional companies remain separate.

The web app suggests source keys from text filenames. To reuse the original
stable keys when replacing sources imported under the previous layout, look
up each file's `source_key` in the [manifest](manifest.json) and enter it in
the corresponding source key field before import. The JSON exports already
contain their original keys.

The [manifest](manifest.json) records original locations, hashes,
source types and stable keys. These are preliminary candidates, not a verified
enterprise dependency graph; see [the inventory](INVENTORY.md) for selection
limits and the incident timestamp inconsistency.

The EnterpriseRAG-Bench v1.0.0 source is © 2026 DanswerAI, Inc., and is used
under the [MIT license](ENTERPRISERAG-LICENSE.txt). Its text is reproduced;
trailing whitespace in individual text files is normalized, and some documents
are packaged into ticket or message exports.

The Solstice Synthetic Enterprise Operations Pack sample is by Solstice AI
Studio, available at its [pinned revision](https://huggingface.co/datasets/solsticestudioai/synthetic-enterprise-ops-pack-sample/tree/7bfaa7560c89f2c7f89b893401092d74a1da0c92),
and is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Selected CSV rows have been converted into text documents or ticket/message
exports; the original field names and values are retained, with trailing
whitespace in text files normalized. Source IDs remain
dataset-specific and the companies must not be treated as one organization.

The [verification record](VERIFICATION.md) documents the live batch import,
two searches and citations, repeatable browser command, and remaining review
limits. The selected relationships are not a verified dependency graph.
