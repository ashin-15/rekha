"""Validate the versioned P01 API examples without a running service."""

import json
from hashlib import sha256
from pathlib import Path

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
    entities = {item["id"]: item for item in impact["entities"]}
    edges = {item["id"]: item for item in impact["edges"]}
    require(
        all(
            item["environment"] in (None, request["environment"])
            for item in entities.values()
        ),
        "Impact includes entities outside the request environment",
    )
    for path in impact["paths"]:
        nodes = path["entity_ids"]
        require(
            nodes[0] == request["root_entity_id"] and set(nodes) <= entities.keys(),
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
                edge["scope"]["environment"] == request["environment"]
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
    check_review(payloads, evidence_index)
    print(f"OpenAPI {version}: {len(payloads) + 1} example payloads passed.")


if __name__ == "__main__":
    main()
