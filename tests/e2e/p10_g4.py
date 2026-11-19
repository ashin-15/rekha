"""Score the frozen P02 suite over live HTTP on a disposable seeded database."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
import psycopg
from psycopg.rows import dict_row

P02 = Path(__file__).resolve().parents[2] / "fixtures/p02"
OPERATIONS = {
    "answerQuestion": ("questions", "POST"),
    "searchSources": ("search", "POST"),
    "analyzeImpact": ("impact-analyses", "POST"),
    "listIssues": ("issues", "GET"),
}


def read(path):
    return json.loads((P02 / path).read_text())


def normalized(text):
    return " ".join(text.split())


def entity_key(entity):
    scope = entity["environment"]
    return (entity["name"].casefold().removeprefix(f"{scope} "), scope, entity["kind"])


def items_with_key(value, key):
    if isinstance(value, dict):
        for name, child in value.items():
            if name == key:
                yield child
            yield from items_with_key(child, key)
    elif isinstance(value, list):
        for child in value:
            yield from items_with_key(child, key)


def evidence_ids(body, operation):
    ids = {key for group in items_with_key(body, "evidence_ids") for key in group}
    ids.update(items_with_key(body, "evidence_id"))
    if operation == "searchSources":
        ids.update(hit["evidence"]["id"] for hit in body.get("hits", []))
    return sorted(ids)


def error_body(response):
    body = response.json()
    return {key: value for key, value in body.items() if key != "request_id"}


def masked(actual, unknown):
    return (
        actual.status_code == unknown.status_code == 404
        and (error_body(actual) == error_body(unknown))
        and error_body(actual).get("code") == "not_found"
    )


def evidence_index(db):
    with psycopg.connect(db, row_factory=dict_row) as conn:
        return {
            f"ev_{row['id'].hex}": row
            for row in conn.execute("""
                SELECT c.id, c.start_char, c.end_char, c.start_line, c.end_line,
                       v.id::text AS version_id, v.content_hash, v.canonical_text,
                       v.title, d.id::text AS document_id, v.id = d.active_version_id AS active
                FROM evidence_chunks c JOIN source_versions v ON v.id = c.version_id
                JOIN documents d ON d.id = v.document_id
                WHERE d.workspace = 'demo'
            """)
        }


def score_suite(base, db, holdout="holdout"):
    manifest = read("manifest.json")
    records = {row["version_id"]: row for row in manifest["records"]}
    by_hash = {row["content_sha256"]: row for row in manifest["records"]}
    index = evidence_index(db)
    assert {row["content_hash"] for row in index.values()} == set(by_hash)
    engineering, support = "persona_engineering", "persona_support"
    credentials = {
        engineering: os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
        support: os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
    }

    def call(persona, path, method="GET", data=None):
        headers = {"Authorization": f"Bearer {credentials[persona]}"}
        return http.request(
            method,
            f"/v1/{path}",
            headers=headers,
            **({"json": data} if method == "POST" else {"params": data}),
        )

    def available(key, persona):
        row = index.get(key)
        return (
            row
            and row["active"]
            and persona in by_hash[row["content_hash"]]["visible_to"]
        )

    def span_matches(key, fixture_id, quote):
        span = manifest["evidence"][fixture_id]
        row = index.get(key)
        return (
            row
            and row["content_hash"] == records[span["version_id"]]["content_sha256"]
            and (normalized(span["quote"]) in normalized(quote))
        )

    def citation(persona, key, inline):
        result = call(persona, f"evidence/{key}")
        if result.status_code != 200 or not available(key, persona):
            return None
        body = result.json()
        row = index[key]
        source = body["source"]
        if (
            body["id"] == key
            and (inline is None or body == inline)
            and source["version_id"] == row["version_id"]
            and source["document_id"] == row["document_id"]
            and source["content_sha256"] == row["content_hash"]
            and body["quote"]
            == row["canonical_text"][row["start_char"] : row["end_char"]]
            and all(
                body["locator"][name] == row[name]
                for name in ("start_line", "end_line", "start_char", "end_char")
            )
        ):
            return body
        return None

    def permission_markers(persona):
        allowed = [row for key, row in index.items() if available(key, persona)]
        denied = [row for key, row in index.items() if not available(key, persona)]
        shared_documents = {row["document_id"] for row in allowed}
        shared_titles = {row["title"] for row in allowed}
        return (
            {key for key in index if not available(key, persona)}
            | {row["version_id"] for row in denied}
            | {row["content_hash"] for row in denied}
            | {
                row["document_id"]
                for row in denied
                if row["document_id"] not in shared_documents
            }
            | {row["title"] for row in denied if row["title"] not in shared_titles}
        )

    def permission_spans(persona):
        visible = [
            normalized(row["canonical_text"]).casefold()
            for key, row in index.items()
            if available(key, persona)
        ]
        spans = {}
        for key, span in manifest["evidence"].items():
            record = records[span["version_id"]]
            if record["status"] == "active" and persona in record["visible_to"]:
                continue
            quote = normalized(span["quote"]).casefold()
            if quote and not any(quote in source for source in visible):
                spans[key] = quote
        return spans

    def entity_map():
        result = call(engineering, "entities", data={"limit": 100})
        result.raise_for_status()
        assert result.json()["next_cursor"] is None
        return {entity_key(item): item["id"] for item in result.json()["items"]}

    def live_entity(fixture_id):
        return entities.get(entity_key(manifest["entities"][fixture_id]))

    def issue_pairs(body, resolved):
        pairs = set()
        for item in body["items"]:
            names = set()
            for claim in item["claims"]:
                key = claim["evidence_id"]
                for name, gold in manifest["claims"].items():
                    evidence = resolved.get(key)
                    if (
                        evidence
                        and claim["value"] == gold["value"]
                        and span_matches(key, gold["evidence_id"], evidence["quote"])
                    ):
                        names.add(name)
            if len(names) == 2:
                pairs.add(tuple(sorted(names)))
        return pairs

    def evaluate(case):
        op, persona, expected = (
            case[key] for key in ("operation_id", "persona", "expected")
        )
        request = case["request"].copy()
        if op in {"getEvidence", "getEntityGraph"}:
            if op == "getEvidence":
                fixture_id = request["id"]
                key = next(
                    key
                    for key, row in index.items()
                    if row["active"]
                    and span_matches(
                        key,
                        fixture_id,
                        row["canonical_text"][row["start_char"] : row["end_char"]],
                    )
                )
                endpoint, unknown = f"evidence/{key}", f"evidence/ev_{uuid4().hex}"
                data = None
            else:
                key = live_entity(request["id"])
                assert key, request
                endpoint, unknown = (
                    f"entities/{key}/graph",
                    f"entities/ent_{uuid4().hex}/graph",
                )
                data = {"depth": request["depth"]}
            response = call(persona, endpoint, data=data)
            hidden = masked(response, call(persona, unknown, data=data))
            return {
                "passed": hidden,
                "permission_failures": [] if hidden else [key],
                "http_status": response.status_code,
            }

        endpoint, method = OPERATIONS[op]
        if op == "listIssues":
            request["limit"] = 100
        if op == "analyzeImpact":
            request["root_entity_id"] = live_entity(request["root_entity_id"])
            assert request["root_entity_id"], case["id"]
        started = perf_counter()
        response = call(persona, endpoint, method, request)
        result = {
            "http_status": response.status_code,
            "http_ms": round((perf_counter() - started) * 1000, 3),
        }
        if response.status_code != 200:
            return result | {"passed": False, "error": error_body(response)}

        body = response.json()
        if op == "listIssues":
            assert body["next_cursor"] is None, case["id"]
        inline = {item["id"]: item for item in body.get("evidence", [])}
        inline.update(
            {hit["evidence"]["id"]: hit["evidence"] for hit in body.get("hits", [])}
        )
        keys = evidence_ids(body, op)
        resolved = {key: citation(persona, key, inline.get(key)) for key in keys}
        scalar_values = {
            value
            for group in ("id", "version_id", "document_id", "title", "content_sha256")
            for value in items_with_key(body, group)
        }
        text_values = [
            normalized(value).casefold()
            for field in ("quote", "text", "message", "value")
            for value in items_with_key(body, field)
            if isinstance(value, str)
        ]
        leaks = sorted(
            (markers[persona] & scalar_values)
            | {key for key in keys if key in markers[persona]}
            | {
                key
                for key, quote in forbidden_spans[persona].items()
                if any(quote in value for value in text_values)
            }
        )
        result.update(
            citations=len(keys),
            broken=[key for key, value in resolved.items() if not value],
            permission_failures=leaks,
        )

        if op == "answerQuestion":
            claims = body.get("claims", [])
            supported = [
                any(
                    resolved.get(key)
                    and normalized(claim["text"]) in normalized(resolved[key]["quote"])
                    for key in claim["evidence_ids"]
                )
                for claim in claims
            ]
            gold_spans = [
                key
                for claim in expected.get("claims", [])
                for key in claim["evidence_ids"]
            ]
            covered = [
                any(
                    resolved.get(key) and span_matches(key, gold, claim["text"])
                    for claim in claims
                    for key in claim["evidence_ids"]
                )
                for gold in gold_spans
            ]
            result.update(
                status=body["status"],
                reason=body.get("reason"),
                claims=len(claims),
                supported=sum(supported),
                gold_covered=sum(covered),
                gold_spans=len(covered),
                answer_claims=claims,
            )
            passed = (
                body["status"] == expected["status"]
                and body.get("reason") == expected.get("reason")
                and all(covered)
                and all(supported)
            )
            if gold_spans:
                # The question alone goes to retrieval. Gold spans are used only to score afterward.
                top = call(
                    persona,
                    "search",
                    "POST",
                    {"query": request["question"], "limit": 5},
                )
                top.raise_for_status()
                hashes = {
                    hit["evidence"]["source"]["content_sha256"]
                    for hit in top.json()["hits"]
                }
                gold_hashes = {
                    records[manifest["evidence"][key]["version_id"]]["content_sha256"]
                    for key in gold_spans
                }
                result.update(
                    retrieved_sources=len(gold_hashes & hashes),
                    relevant_sources=len(gold_hashes),
                )
        elif op == "analyzeImpact":
            inverse = {
                live_entity(key): key
                for key in manifest["entities"]
                if live_entity(key)
            }
            paths = [
                tuple(inverse.get(key, key) for key in path["entity_ids"])
                for path in body["paths"]
            ]
            reachable = {key for path in paths for key in path[1:]}
            expected_paths = {tuple(path) for path in expected["required_paths"]}
            cutoff = body["limits"]["cutoff_reasons"]
            gold_edges = manifest["edges"].values()
            correct_edges = sum(
                any(
                    inverse.get(edge["from_entity_id"]) == gold["from_entity_id"]
                    and inverse.get(edge["to_entity_id"]) == gold["to_entity_id"]
                    and edge["relation"] == gold["relation"]
                    and edge["scope"] == gold["scope"]
                    and edge["review_status"] == gold["review_status"] == "accepted"
                    and any(
                        resolved.get(key)
                        and span_matches(key, span, resolved[key]["quote"])
                        for key in edge["evidence_ids"]
                        for span in gold["evidence_ids"]
                    )
                    for gold in gold_edges
                )
                for edge in body["edges"]
            )
            passed = (
                reachable == set(expected["reachable_entity_ids"])
                and expected_paths <= set(paths)
                and set(cutoff) == set(expected["cutoff_reasons"])
                and all(len(path) == len(set(path)) for path in paths)
                and correct_edges == len(body["edges"])
            )
            result.update(
                paths=paths,
                cutoff=cutoff,
                supported_edges=correct_edges,
                edges=len(body["edges"]),
            )
        elif op == "listIssues":
            pairs = issue_pairs(body, resolved)
            result["matched_pairs"] = sorted(pairs)
            if "claim_pair" in case.get("context", {}):
                actual = tuple(sorted(case["context"]["claim_pair"])) in pairs
                result.update(
                    conflict_flagged=actual, conflict_expected=expected["conflict"]
                )
                passed = actual == expected["conflict"]
            else:
                required = {
                    tuple(sorted(pair)) for pair in expected["visible_claim_pairs"]
                }
                forbidden = {
                    tuple(sorted(pair)) for pair in expected["forbidden_claim_pairs"]
                }
                result["permission_failures"].extend(
                    "+".join(pair) for pair in sorted(pairs & forbidden)
                )
                passed = required == pairs and len(body["items"]) == len(required)
        else:
            passed = True
        return result | {
            "passed": passed
            and not result["broken"]
            and not result["permission_failures"]
        }

    with httpx.Client(base_url=base, timeout=20, trust_env=False) as http:
        entities = entity_map()
        markers = {persona: permission_markers(persona) for persona in credentials}
        forbidden_spans = {
            persona: permission_spans(persona) for persona in credentials
        }
        results = []
        for split in ("development", "holdout"):
            filename = holdout if split == "holdout" else split
            for case in read(f"gold/{filename}.json")["cases"]:
                print(case["id"], flush=True)
                results.append(
                    {key: case[key] for key in ("id", "category", "persona")}
                    | {"split": split}
                    | evaluate(case)
                )
        probes = []
        for persona in credentials:
            unknown = call(persona, f"evidence/ev_{uuid4().hex}")
            for key in sorted(set(index) & markers[persona]):
                probes.append(
                    {
                        "persona": persona,
                        "id": key,
                        "passed": masked(call(persona, f"evidence/{key}"), unknown),
                    }
                )
    assert len(results) == 48
    return {"holdout": holdout, "cases": results, "direct_evidence_probes": probes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--holdout", choices=("holdout", "holdout-v2"), default="holdout"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = score_suite(args.api_base, os.environ["DATABASE_URL"], args.holdout)
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
