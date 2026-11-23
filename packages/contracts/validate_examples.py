"""Validate the versioned P01 API examples without a running service."""

import json
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import yaml
from jsonschema import Draft202012Validator
from openapi_spec_validator import validate_spec

CONTRACT_DIR = Path(__file__).resolve().parent


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_payload(spec, schema, payload):
    root = {**schema, "components": spec["components"]}
    Draft202012Validator(
        root, format_checker=Draft202012Validator.FORMAT_CHECKER
    ).validate(payload)


def media_entries(spec):
    for path in spec["paths"].values():
        for operation in path.values():
            if "requestBody" in operation:
                for media in operation["requestBody"]["content"].values():
                    yield media, None
            for status, response in operation["responses"].items():
                if "$ref" in response:
                    prefix = "#/components/responses/"
                    require(
                        response["$ref"].startswith(prefix),
                        "Expected a local response reference",
                    )
                    response = spec["components"]["responses"][
                        response["$ref"][len(prefix) :]
                    ]
                for media in response.get("content", {}).values():
                    yield media, status


def validate_external_examples(spec, example_dir):
    payloads = {}
    for media, status in media_entries(spec):
        require(media.get("examples"), f"No examples for {media['schema']}")
        for example in media["examples"].values():
            path = (CONTRACT_DIR / example["externalValue"]).resolve()
            require(
                path.parent == example_dir,
                f"Example outside the contract version: {path}",
            )
            payload = load_json(path)
            validate_payload(spec, media["schema"], payload)
            if status is not None and int(status) >= 400:
                require(
                    payload["request_id"] and path.stem.startswith(f"error-{status}-"),
                    f"Error sample does not match HTTP {status}: {path.name}",
                )
            payloads[path.stem] = payload
    return payloads


def check_ingestion(spec, payloads, example_dir):
    export_schema = {"$ref": "#/components/schemas/ExportFile"}
    validate_payload(
        spec, export_schema, load_json(example_dir / "export-file-valid.json")
    )
    export = json.loads(payloads["createIngestion-request-export"]["file"])
    validate_payload(spec, export_schema, export)
    records = export["records"]
    duplicate = payloads["createIngestion-response-partial"]["rejected_sources"][0]
    row = duplicate["input_index"]
    require(
        duplicate["code"] == "duplicate_source_key"
        and records[row]["source_key"]
        in {record["source_key"] for record in records[:row]},
        "Expected the rejected export row to repeat a preceding source key",
    )
    job = payloads["getJob-response-partial"]
    require(
        job["id"] == payloads["createIngestion-response-partial"]["job_id"],
        "Export job must match ingestion acknowledgement",
    )
    require(
        job["counts"]["failed"] == 1 and job["errors"] == [duplicate],
        "Export job must report the same rejected row",
    )
    require(
        payloads["getJob-response-running"]["id"]
        == payloads["createIngestion-response-ok"]["job_id"],
        "Intake job ID mismatch",
    )
    require(
        payloads["getJob-response-cleanup"]["id"]
        == payloads["deleteDocument-response-ok"]["job_id"],
        "Cleanup job ID mismatch",
    )


def check_evidence(payloads):
    index = {
        value["id"]: value
        for key, value in payloads.items()
        if key.startswith("getEvidence-response-")
    }
    for evidence in index.values():
        locator = evidence["locator"]
        quote = evidence["quote"]
        require(
            locator["end_char"] - locator["start_char"] == len(quote),
            f"Inconsistent character bounds for {evidence['id']}",
        )
        require(
            locator["end_line"] - locator["start_line"] == quote.count("\n"),
            f"Inconsistent line bounds for {evidence['id']}",
        )
    markdown = payloads["createIngestion-request-markdown"]["file"]
    ordering = index["ev_ordering_dependency"]
    locator = ordering["locator"]
    require(
        markdown[locator["start_char"] : locator["end_char"]] == ordering["quote"],
        "Ordering citation must identify the exact uploaded characters",
    )
    require(
        sha256(markdown.encode("utf-8")).hexdigest()
        == ordering["source"]["content_sha256"],
        "Ordering citation must identify the original upload hash",
    )
    for hit in payloads["searchSources-response-ok"]["hits"]:
        require(
            hit["evidence"] == index.get(hit["evidence"]["id"]),
            "Search evidence differs from citation",
        )
    answer = payloads["answerQuestion-response-answered"]
    visible_ids = {item["id"] for item in answer["evidence"]}
    for item in answer["evidence"]:
        require(item == index.get(item["id"]), "Answer evidence differs from citation")
    for claim in answer["claims"]:
        require(
            set(claim["evidence_ids"]) <= visible_ids,
            "Claim cites evidence absent from its response",
        )
    return index


def check_graph_and_impact(payloads, evidence_index):
    for edge in payloads["getEntityGraph-response-ok"]["edges"]:
        require(
            set(edge["evidence_ids"]) <= evidence_index.keys(),
            "Graph edge has unresolved evidence",
        )
    request = payloads["analyzeImpact-request-ok"]
    impact = payloads["analyzeImpact-response-ok"]
    for field in ("root_entity_id", "environment", "as_of"):
        require(request[field] == impact[field], f"Impact scope mismatch on {field}")
    check_impact(impact, evidence_index)


def check_impact(impact, evidence_index):
    entities = {item["id"]: item for item in impact["entities"]}
    edges = {item["id"]: item for item in impact["edges"]}
    require(
        all(
            item["environment"] in (None, impact["environment"])
            for item in entities.values()
        ),
        "Impact includes entities outside the request environment",
    )
    for path in impact["paths"]:
        nodes = path["entity_ids"]
        require(
            nodes[0] == impact["root_entity_id"] and set(nodes) <= entities.keys(),
            "Impact path must begin at the changed entity and use listed entities",
        )
        for target, dependent, edge_id in zip(
            nodes[:-1], nodes[1:], path["edge_ids"], strict=True
        ):
            edge = edges[edge_id]
            require(
                edge["relation"] == "depends_on"
                and edge["from_entity_id"] == dependent
                and edge["to_entity_id"] == target,
                "Path must traverse incoming dependencies",
            )
            require(
                edge["scope"]["environment"] == impact["environment"]
                and set(edge["evidence_ids"]) <= evidence_index.keys(),
                "Impact hop uses out-of-scope or unresolved evidence",
            )
    for owner in impact["owners"]:
        require(
            owner["entity_id"] in entities
            and entities[owner["owner_entity_id"]]["kind"] == "team"
            and set(owner["evidence_ids"]) <= evidence_index.keys(),
            "Impact owner lacks a team or evidence",
        )


def check_catalog(spec, payloads, evidence_index):
    request = payloads["createIngestion-request-catalog"]
    require(request["format"] == "backstage_yaml", "Expected a catalog upload")
    raw = request["file"]
    canonical = raw.replace("\r\n", "\n").replace("\r", "\n")
    header, *descriptors = yaml.safe_load_all(canonical)
    validate_payload(
        spec, {"$ref": "#/components/schemas/CatalogSnapshotHeader"}, header
    )
    require(0 < len(descriptors) <= 50, "Expected a populated example snapshot")
    documents = list(yaml.compose_all(canonical, Loader=yaml.SafeLoader))
    upload_hash = sha256(raw.encode("utf-8")).hexdigest()
    citations = {}
    for field, label, expected_path, reference in (
        ("dependsOn", "dependency", "/1/spec/dependsOn/0", "component:identity"),
        ("owner", "owner", "/1/spec/owner", "group:platform"),
    ):
        evidence = payloads[f"getEvidence-response-catalog-{label}"]
        citations[field] = evidence
        source = evidence["source"]
        locator = evidence["locator"]
        require(
            locator["field_path"] == expected_path
            and source["origin"] == "catalog_import"
            and source["content_sha256"] == upload_hash,
            f"Catalog {field} evidence must locate the field in the uploaded source",
        )
        _, document, *segments = locator["field_path"].split("/")
        node = documents[int(document)]
        for segment in segments:
            if isinstance(node, yaml.SequenceNode):
                node = node.value[int(segment)]
            else:
                node = {key.value: value for key, value in node.value}[segment]
        start, end = node.start_mark, node.end_mark
        require(
            isinstance(node, yaml.ScalarNode)
            and node.value == reference
            and (locator["start_char"], locator["end_char"]) == (start.index, end.index)
            and (locator["start_line"], locator["end_line"])
            == (start.line + 1, end.line + 1)
            and evidence["quote"] == canonical[start.index : end.index],
            f"Catalog {field} citation must quote the exact YAML scalar",
        )
    require(
        citations["dependsOn"]["source"] == citations["owner"]["source"],
        "Catalog assertions must cite the same source version",
    )

    impact = payloads["analyzeImpact-response-catalog"]
    check_impact(impact, evidence_index)
    require(
        impact["environment"] == header["environment"]
        and len(impact["paths"]) == len(impact["edges"]) == len(impact["owners"]) == 1,
        "Catalog impact must include only the resolved dependency and owner",
    )
    edge = impact["edges"][0]
    owner = impact["owners"][0]
    require(
        edge["review_status"] == "accepted"
        and edge["evidence_ids"] == [citations["dependsOn"]["id"]]
        and owner["entity_id"] == edge["from_entity_id"]
        and owner["evidence_ids"] == [citations["owner"]["id"]],
        "Catalog impact must cite the asserted dependency and its dependent's owner",
    )
    names = {entity["id"]: entity["name"] for entity in impact["entities"]}
    require(
        names[edge["from_entity_id"]] == "component:commerce/checkout"
        and names[edge["to_entity_id"]] == "component:commerce/identity"
        and names[owner["owner_entity_id"]] == "group:commerce/platform",
        "Catalog impact must resolve references in the declaring namespace",
    )


def check_related_citation(evidence, raw, text, origin):
    canonical = text.replace("\r\n", "\n").replace("\r", "\n")
    locator = evidence["locator"]
    start, end = locator["start_char"], locator["end_char"]
    source = evidence["source"]
    require(
        canonical[start:end] == evidence["quote"]
        and (locator["start_line"], locator["end_line"])
        == (canonical.count("\n", 0, start) + 1, canonical.count("\n", 0, end) + 1)
        and source["origin"] == origin
        and source["content_sha256"] == sha256(raw.encode("utf-8")).hexdigest(),
        f"R5 citation {evidence['id']} must locate the exact uploaded source",
    )


def check_related_work(spec, payloads, evidence_index):
    page = payloads["listRelatedWork-response-ok"]
    items = page["items"]
    root = page["entity_id"]
    require(
        [item["type"] for item in items]
        == ["consumes_api", "decision_context", "provides_api", "ticket_context"]
        and page["next_cursor"] is None
        and len({item["evidence_id"] for item in items}) == len(items),
        "R5 example must have all four types in order with distinct citations",
    )
    rows = {item["type"]: item for item in items}
    check_related_documents(spec, payloads, evidence_index, rows, root)
    check_related_catalog(spec, payloads, evidence_index, rows, root)


def check_related_documents(spec, payloads, evidence_index, rows, root):
    ticket_request = payloads["createIngestion-request-related-ticket"]
    decision_request = payloads["createIngestion-request-related-decision"]
    require(
        ticket_request["format"] == "export_json"
        and decision_request["format"] == "markdown",
        "R5 document examples must use ticket export and Markdown intake",
    )
    export = json.loads(ticket_request["file"])
    validate_payload(spec, {"$ref": "#/components/schemas/ExportFile"}, export)
    (ticket,) = export["records"]
    require(ticket["kind"] == "ticket", "R5 ticket evidence must come from a ticket")
    ticket_raw = json.dumps(
        ticket, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    decision = decision_request["file"]
    for kind, declaration, raw, content, origin, title in (
        (
            "ticket_context",
            "Related-Ticket",
            ticket_raw,
            ticket["text"],
            "ticket_import",
            ticket["title"],
        ),
        (
            "decision_context",
            "Related-Decision",
            decision,
            decision,
            "markdown_upload",
            decision_request["source_key"],
        ),
    ):
        row = rows[kind]
        evidence = evidence_index[row["evidence_id"]]
        check_related_citation(evidence, raw, content, origin)
        require(
            evidence["quote"] == f"{declaration}: {root}"
            and content.splitlines()[0] == evidence["quote"]
            and evidence["locator"]["start_char"] == 0
            and "field_path" not in evidence["locator"]
            and row["title"] == evidence["source"]["title"] == title
            and row["document_id"] == evidence["source"]["document_id"],
            f"R5 {kind} citation must prove the displayed association",
        )


def check_related_catalog(spec, payloads, evidence_index, rows, root):
    catalog_request = payloads["createIngestion-request-related-catalog"]
    require(catalog_request["format"] == "backstage_yaml", "Expected an R5 catalog")
    raw = catalog_request["file"]
    canonical = raw.replace("\r\n", "\n").replace("\r", "\n")
    header, *descriptors = yaml.safe_load_all(canonical)
    validate_payload(
        spec, {"$ref": "#/components/schemas/CatalogSnapshotHeader"}, header
    )
    entities = {}
    for descriptor in descriptors:
        metadata = descriptor["metadata"]
        identity = (
            descriptor["kind"].lower(),
            metadata.get("namespace", "default"),
            metadata["name"],
        )
        key = ["aignite:backstage", header["catalog"], *identity, header["environment"]]
        entities[identity] = (
            "ent_" + uuid5(NAMESPACE_URL, json.dumps(key, separators=(",", ":"))).hex
        )
    require(
        root == entities["component", "commerce", "checkout"]
        and payloads["listRelatedWork-response-empty"]
        == {
            "entity_id": entities["component", "sandbox-tools", "identity"],
            "items": [],
            "next_cursor": None,
        },
        "R5 examples must use the canonical root and the unrelated namespace decoy",
    )

    documents = list(yaml.compose_all(canonical, Loader=yaml.SafeLoader))
    fields = {key.value: value for key, value in documents[1].value}
    component_spec = {key.value: value for key, value in fields["spec"].value}
    api_sources = []
    for kind, field, target, reference in (
        ("consumes_api", "consumesApis", "payments", "commerce/payments"),
        ("provides_api", "providesApis", "refunds", "api:refunds"),
    ):
        row = rows[kind]
        evidence = evidence_index[row["evidence_id"]]
        check_related_citation(evidence, raw, canonical, "catalog_import")
        api_sources.append(evidence["source"])
        locator = evidence["locator"]
        node = component_spec[field].value[0]
        require(
            isinstance(node, yaml.ScalarNode)
            and node.value == reference
            and locator["field_path"] == f"/1/spec/{field}/0"
            and (locator["start_char"], locator["end_char"])
            == (node.start_mark.index, node.end_mark.index)
            and row["component_entity_id"] == root
            and row["api_entity_id"] == entities["api", "commerce", target],
            f"R5 {kind} must cite the exact field and link the canonical endpoints",
        )
    require(
        api_sources[0] == api_sources[1], "R5 API links must share a catalog version"
    )


def check_review(payloads, evidence_index):
    issue = payloads["listIssues-response-ok"]["items"][0]
    left, right = issue["claims"]
    for field in ("subject_entity_id", "property", "scope"):
        require(
            left[field] == right[field],
            f"Conflict claims disagree on scope field {field}",
        )
    require(
        left["value"] != right["value"]
        and left["evidence_id"] != right["evidence_id"]
        and {left["evidence_id"], right["evidence_id"]} <= evidence_index.keys(),
        "Conflict must give two distinct values with resolvable evidence",
    )
    freshness = payloads["listIssues-response-freshness"]["items"][0]
    require(
        freshness["review_due_at"] < freshness["detected_at"]
        and set(freshness["evidence_ids"]) <= evidence_index.keys(),
        "Expected a past review date and resolvable freshness evidence",
    )
    candidate = payloads["listIssues-response-edge-review"]["items"][0]
    require(
        candidate["edge"]["review_status"] == candidate["review_status"] == "open"
        and set(candidate["edge"]["evidence_ids"]) <= evidence_index.keys(),
        "An open edge issue must expose the proposed edge and its evidence",
    )
    review = payloads["reviewIssue-response-ok"]
    require(review["issue_id"] == issue["id"], "Review refers to the wrong issue")
    for field in ("decision", "reason"):
        require(
            review[field] == payloads["reviewIssue-request-ok"][field],
            f"Review mismatch on {field}",
        )


def main():
    spec = yaml.safe_load((CONTRACT_DIR / "openapi.yaml").read_text(encoding="utf-8"))
    validate_spec(spec)
    version = spec["info"]["version"]
    example_dir = CONTRACT_DIR / "examples" / version
    payloads = validate_external_examples(spec, example_dir)
    require(
        {path.stem for path in example_dir.glob("*.json")}
        == payloads.keys() | {"export-file-valid"},
        "The contract version contains missing or unreferenced payloads",
    )
    evidence_index = check_evidence(payloads)
    check_ingestion(spec, payloads, example_dir)
    check_graph_and_impact(payloads, evidence_index)
    check_catalog(spec, payloads, evidence_index)
    check_related_work(spec, payloads, evidence_index)
    check_review(payloads, evidence_index)
    print(f"OpenAPI {version}: {len(payloads) + 1} example payloads passed.")


if __name__ == "__main__":
    main()
