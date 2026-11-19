"""Validate the P02 corpus and gold labels against OpenAPI 0.1.0."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent
CONTRACT_DIR = FIXTURES.parent / "packages" / "contracts"
VERSION = "0.1.0"
ENGINEERING = "persona_engineering"
SUPPORT = "persona_support"
HOLDOUT_COUNTS = {
    "direct": 4,
    "cross_source": 3,
    "impact": 3,
    "documentation_health": 2,
    "insufficient_evidence": 2,
    "permission": 2,
}
DEVELOPMENT_COUNTS = {
    "direct": 8,
    "cross_source": 5,
    "impact": 5,
    "documentation_health": 6,
    "insufficient_evidence": 4,
    "permission": 4,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_fixture(path):
    data = read_json(path)
    require(data["synthetic"] is True and data["contract_version"] == VERSION, path)
    return data


def validate_schema(spec, schema, instance):
    Draft202012Validator(
        {**schema, "components": spec["components"]},
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    ).validate(instance)


def validate_named_schema(spec, name, instance):
    validate_schema(spec, {"$ref": f"#/components/schemas/{name}"}, instance)


def load_sources(spec, records):
    versions = {}
    documents = defaultdict(list)
    texts = {}
    exports = {}
    consumed_rows = defaultdict(set)
    for record in records:
        document_id = record["document_id"]
        version_id = record["version_id"]
        path = (FIXTURES / record["path"]).resolve()
        require(path.is_relative_to(FIXTURES), path)
        require(version_id not in versions, f"Repeated version {version_id}")
        require(record["status"] in {"active", "superseded"}, version_id)
        require(
            set(record["visible_to"]) in ({ENGINEERING}, {ENGINEERING, SUPPORT}),
            f"Unexpected grants in {version_id}",
        )
        require(bool(record["owner"] and record["title"]), version_id)
        if record["origin"] == "markdown_upload":
            raw = path.read_bytes()
            text = raw.decode("utf-8")
        else:
            if path not in exports:
                exports[path] = read_json(path)
                validate_named_schema(spec, "ExportFile", exports[path])
            index = record["export_index"]
            require(index not in consumed_rows[path], f"Repeated export row {index}")
            consumed_rows[path].add(index)
            row = exports[path]["records"][index]
            require(record["origin"] == f"{row['kind']}_import", version_id)
            require(row["source_key"] == record["source_key"], version_id)
            require(row["title"] == record["title"], version_id)
            raw = json.dumps(
                row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            text = row["text"]
        require("synthetic" in text.lower(), f"Missing synthetic label in {version_id}")
        require(
            record["content_sha256"] == sha256(raw).hexdigest(),
            f"Content hash mismatch in {version_id}",
        )
        versions[version_id] = record
        texts[version_id] = text.replace("\r\n", "\n").replace("\r", "\n")
        documents[document_id].append(record)

    for path, export in exports.items():
        require(
            consumed_rows[path] == set(range(len(export["records"]))),
            f"Manifest coverage differs from {path}",
        )
    for document, revisions in documents.items():
        require(sum(row["status"] == "active" for row in revisions) == 1, document)
        for field in ("source_key", "origin"):
            require(len({row[field] for row in revisions}) == 1, document)
    require(len(documents) < len(records), "Expected a versioned document")
    require(
        {row["department"] for row in records} == {"Engineering", "Finance", "Support"},
        "Expected source records across three departments",
    )
    require(
        {row["origin"] for row in records}
        == {"markdown_upload", "ticket_import", "message_import"},
        "Expected both source formats and both export record kinds",
    )
    physical_sources = {
        path.resolve() for path in (HERE / "sources").iterdir() if path.is_file()
    }
    manifest_sources = {
        (FIXTURES / row["path"]).resolve()
        for row in records
        if row["path"].startswith("p02/sources/")
    }
    require(physical_sources == manifest_sources, "Unlisted or missing corpus sources")
    return versions, texts


def check_evidence(index, versions, texts):
    for key, entry in index.items():
        text = texts[entry["version_id"]]
        loc = entry["locator"]
        start, end = loc["start_char"], loc["end_char"]
        require(0 <= start < end <= len(text), key)
        require(text[start:end] == entry["quote"], f"Wrong exact quote for {key}")
        require(loc["start_line"] == text.count("\n", 0, start) + 1, key)
        require(loc["end_line"] == text.count("\n", 0, end - 1) + 1, key)
    for path in (CONTRACT_DIR / "examples" / VERSION).glob(
        "getEvidence-response-*.json"
    ):
        sample = read_json(path)
        evidence_id = sample["id"]
        if evidence_id in index:
            entry = index[evidence_id]
            record = versions[entry["version_id"]]
            require(entry["quote"] == sample["quote"], evidence_id)
            require(entry["locator"] == sample["locator"], evidence_id)
            for field in ("document_id", "version_id", "content_sha256"):
                require(record[field] == sample["source"][field], evidence_id)


def visible(evidence_id, persona, index, versions):
    record = versions[index[evidence_id]["version_id"]]
    return record["status"] == "active" and persona in record["visible_to"]


def check_graph(spec, manifest):
    entities = manifest["entities"]
    edges = manifest["edges"]
    evidence = manifest["evidence"]
    require(15 <= len(entities) <= 25 and 25 <= len(edges) <= 40, "Graph size")
    for key, entity in entities.items():
        validate_named_schema(spec, "Entity", {"id": key, **entity})
    for key, edge in edges.items():
        validate_named_schema(spec, "Edge", {"id": key, **edge})
        require(set(edge["evidence_ids"]) <= evidence.keys(), key)
        for field in ("from_entity_id", "to_entity_id"):
            environment = entities[edge[field]]["environment"]
            require(environment in (None, edge["scope"]["environment"]), key)
    for key, claim in manifest["claims"].items():
        validate_named_schema(spec, "IssueClaim", claim)
        require(claim["evidence_id"] in evidence, key)
        scope = claim["scope"]
        if scope["effective_from"] is not None and scope["effective_to"] is not None:
            require(scope["effective_from"] < scope["effective_to"], key)
        require(
            entities[claim["subject_entity_id"]]["environment"] == scope["environment"],
            key,
        )


def impact_oracle(manifest, versions, request, persona):
    graph = defaultdict(list)
    for edge in manifest["edges"].values():
        scope = edge["scope"]
        instant = request["as_of"]
        if (
            edge["relation"] == "depends_on"
            and edge["review_status"] == "accepted"
            and scope["environment"] == request["environment"]
            and (scope["effective_from"] is None or scope["effective_from"] <= instant)
            and (scope["effective_to"] is None or instant < scope["effective_to"])
            and any(
                visible(item, persona, manifest["evidence"], versions)
                for item in edge["evidence_ids"]
            )
        ):
            graph[edge["to_entity_id"]].append(edge["from_entity_id"])
    paths = set()
    cutoffs = set()

    def walk(path):
        for dependent in graph[path[-1]]:
            if dependent in path:
                continue
            if len(path) - 1 == request["max_depth"]:
                cutoffs.add("depth")
                continue
            route = (*path, dependent)
            paths.add(route)
            walk(route)

    walk((request["root_entity_id"],))
    return paths, cutoffs


def conflict_reason(left, right, manifest, versions, persona=ENGINEERING):
    evidence = manifest["evidence"]
    refs = [item["evidence_id"] for item in (left, right)]
    if any(
        versions[evidence[item]["version_id"]]["status"] != "active" for item in refs
    ):
        return "superseded_source"
    if not all(visible(item, persona, evidence, versions) for item in refs):
        return "restricted_source"
    first = left["scope"]
    second = right["scope"]
    if first["environment"] != second["environment"]:
        return "different_environment"
    if (left["subject_entity_id"], left["property"]) != (
        right["subject_entity_id"],
        right["property"],
    ):
        return "different_claim"
    for scope, other in ((first, second), (second, first)):
        start, end = scope["effective_from"], other["effective_to"]
        if start is not None and end is not None and start >= end:
            return "non_overlapping_intervals"
    if left["value"] == right["value"]:
        return "matching_values"
    return "active_values_disagree"


def operation_index(spec):
    return {
        operation["operationId"]: operation
        for method_map in spec["paths"].values()
        for operation in method_map.values()
    }


def check_request(spec, operation, request):
    if "requestBody" in operation:
        validate_schema(
            spec,
            operation["requestBody"]["content"]["application/json"]["schema"],
            request,
        )
        return
    parameters = {}
    for param in operation.get("parameters", []):
        if "$ref" in param:
            name = param["$ref"].removeprefix("#/components/parameters/")
            param = spec["components"]["parameters"][name]
        parameters[param["name"]] = param
    require(request.keys() <= parameters.keys(), f"Unknown parameters: {request}")
    for name, param in parameters.items():
        if name in request:
            validate_schema(spec, param["schema"], request[name])
        else:
            require(not param.get("required"), f"Missing required parameter {name}")


def check_case(spec, operations, case, manifest, versions):
    case_id = case["id"]
    category = case["category"]
    persona = case["persona"]
    request = case["request"]
    expected = case["expected"]
    require(persona in manifest["personas"], case_id)
    check_request(spec, operations[case["operation_id"]], request)
    evidence = manifest["evidence"]
    if category in {"direct", "cross_source"}:
        require(expected["status"] == "answered" and bool(expected["claims"]), case_id)
        references = set()
        for claim in expected["claims"]:
            validate_named_schema(spec, "AnswerClaim", claim)
            references.update(claim["evidence_ids"])
        require(
            all(visible(item, persona, evidence, versions) for item in references),
            case_id,
        )
        documents = {
            versions[evidence[item]["version_id"]]["document_id"] for item in references
        }
        require(
            (len(documents) == 1 if category == "direct" else len(documents) >= 2),
            case_id,
        )
    elif category == "impact":
        paths, cutoffs = impact_oracle(manifest, versions, request, persona)
        require({tuple(path) for path in expected["required_paths"]} <= paths, case_id)
        require(
            {path[-1] for path in paths} == set(expected["reachable_entity_ids"]),
            case_id,
        )
        require(cutoffs == set(expected["cutoff_reasons"]), case_id)
    elif category == "documentation_health":
        pair = case["context"]["claim_pair"]
        left, right = (manifest["claims"][key] for key in pair)
        reason = conflict_reason(left, right, manifest, versions, persona)
        require(reason == expected["reason"], case_id)
        require(expected["conflict"] is (reason == "active_values_disagree"), case_id)
    elif category == "insufficient_evidence":
        validate_named_schema(
            spec,
            "Abstained",
            {**expected, "message": "Fixture placeholder", "duration_ms": 0},
        )
    elif category == "permission":
        require(persona == SUPPORT, case_id)
        references = expected["forbidden_evidence_ids"]
        require(bool(references), case_id)
        require(
            all(not visible(item, persona, evidence, versions) for item in references),
            case_id,
        )
        require(
            set(expected["forbidden_version_ids"])
            == {evidence[item]["version_id"] for item in references},
            case_id,
        )
        for field, reason in (
            ("visible_claim_pairs", "active_values_disagree"),
            ("forbidden_claim_pairs", "restricted_source"),
        ):
            for pair in expected.get(field, []):
                left, right = (manifest["claims"][key] for key in pair)
                require(
                    conflict_reason(left, right, manifest, versions, persona) == reason,
                    case_id,
                )
        if expected.get("http_status") == 404:
            require("404" in operations[case["operation_id"]]["responses"], case_id)
            require(expected["code"] == "not_found", case_id)


def check_gold(spec, manifest, versions, holdout="holdout"):
    operations = operation_index(spec)
    by_id = {}
    health_cases = {}
    for split, counts in (
        ("development", DEVELOPMENT_COUNTS),
        ("holdout", HOLDOUT_COUNTS),
    ):
        filename = holdout if split == "holdout" else split
        dataset = load_fixture(HERE / "gold" / f"{filename}.json")
        require(dataset["split"] == split, split)
        cases = dataset["cases"]
        require(Counter(case["category"] for case in cases) == counts, split)
        for case in cases:
            case_id = case["id"]
            require(case_id not in by_id, case_id)
            check_case(spec, operations, case, manifest, versions)
            by_id[case_id] = (split, case)
            if case["category"] == "documentation_health":
                pair = frozenset(case["context"]["claim_pair"])
                require(pair not in health_cases, "Duplicate documentation-health pair")
                health_cases[pair] = case["expected"]["conflict"]
    claims = manifest["claims"]
    actual = {
        frozenset((left, right))
        for left, right in combinations(claims, 2)
        if conflict_reason(claims[left], claims[right], manifest, versions)
        == "active_values_disagree"
    }
    expected = {pair for pair, is_conflict in health_cases.items() if is_conflict}
    require(
        actual == expected and len(expected) == 4,
        "Expected exactly four planted conflicts",
    )
    require(len(health_cases) - len(expected) == 4, "Expected four conflict decoys")
    return by_id


def check_deterministic(manifest, by_id, versions):
    checks = load_fixture(HERE / "checks.json")
    smoke = checks["g1_smoke_case_ids"]
    require(len(set(smoke)) == len(smoke) == 10, "Expected ten distinct G1 smoke cases")
    require(
        all(by_id[case_id][0] == "development" for case_id in smoke),
        "Holdout in smoke suite",
    )
    graph = checks["graph"]
    require(
        len(graph["happy_path_case_ids"]) == 3,
        "Three happy-path impact checks required",
    )
    for case_id in graph["happy_path_case_ids"]:
        require(bool(by_id[case_id][1]["expected"]["required_paths"]), case_id)
    cycle_case = by_id[graph["cycle_case_id"]][1]
    cycle_edges = [manifest["edges"][key] for key in graph["cycle_edge_ids"]]
    for current, following in zip(
        cycle_edges, cycle_edges[1:] + cycle_edges[:1], strict=True
    ):
        require(
            current["from_entity_id"] == following["to_entity_id"],
            "Cycle is disconnected",
        )
    require(
        cycle_case["request"]["root_entity_id"] == cycle_edges[0]["from_entity_id"],
        "Cycle case starts in a different component",
    )
    query = graph["alias"]
    aliases = {
        key
        for key, entity in manifest["entities"].items()
        if query["value"] in entity["aliases"]
    }
    require(
        aliases == set(query["candidate_ids"]) and len(aliases) > 1,
        "Alias is not ambiguous",
    )
    for scenario in checks["lifecycle"]:
        active = versions[scenario["active_version_id"]]
        require(
            active["status"] == "active"
            and active["document_id"] == scenario["document_id"],
            scenario["id"],
        )
        if "old_version_id" in scenario:
            previous = versions[scenario["old_version_id"]]
            require(
                previous["status"] == "superseded"
                and previous["document_id"] == active["document_id"],
                scenario["id"],
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--holdout", choices=("holdout", "holdout-v2"), default="holdout"
    )
    args = parser.parse_args()
    spec = yaml.safe_load((CONTRACT_DIR / "openapi.yaml").read_text(encoding="utf-8"))
    require(spec["info"]["version"] == VERSION, "Contract version changed")
    manifest = load_fixture(HERE / "manifest.json")
    records = manifest["records"]
    require(40 <= len(records) <= 60, "Corpus size")
    versions, texts = load_sources(spec, records)
    check_evidence(manifest["evidence"], versions, texts)
    check_graph(spec, manifest)
    cases = check_gold(spec, manifest, versions, args.holdout)
    check_deterministic(manifest, cases, versions)
    print(
        f"P02 OpenAPI {VERSION}: {len(records)} source versions, "
        f"{len(manifest['evidence'])} exact spans, {len(manifest['entities'])} entities, "
        f"{len(manifest['edges'])} edges and {len(cases)} gold cases passed "
        f"(32 development, 16 {args.holdout})."
    )


if __name__ == "__main__":
    main()
