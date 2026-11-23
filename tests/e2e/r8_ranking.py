"""Compare exact passage retrieval on frozen R8 development or reserved cases."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median
from time import perf_counter
from uuid import uuid4

import httpx
from p10_g4 import P02, evidence_index, masked

R8_DEVELOPMENT = P02.parent / "r8/development.json"
LIMIT = 10
PERSONAS = ("persona_engineering", "persona_support")


def load_fixture(path):
    content = (P02 / path).read_bytes()
    return json.loads(content), hashlib.sha256(content).hexdigest()


def ranking_queries(cases):
    for case in cases:
        request = case["request"]
        expected = case["expected"]
        if case["operation_id"] == "answerQuestion":
            passages = sorted(
                {
                    key
                    for claim in expected.get("claims", [])
                    for key in claim["evidence_ids"]
                }
            )
            yield case, request["question"], passages
        elif case["operation_id"] == "searchSources":
            yield case, request["query"], expected.get("evidence_ids", [])


def expected_ids(index, records, spans, persona, gold_ids):
    expected = {}
    for fixture_id in gold_ids:
        span = spans[fixture_id]
        record = records[span["version_id"]]
        if record["status"] != "active" or persona not in record["visible_to"]:
            raise ValueError(f"Gold passage {fixture_id} is not active and visible")
        start, end = (span["locator"][field] for field in ("start_char", "end_char"))
        expected[fixture_id] = sorted(
            key
            for key, row in index.items()
            if row["active"]
            and row["content_hash"] == record["content_sha256"]
            and row["start_char"] <= start < end <= row["end_char"]
            and row["canonical_text"][start:end] == span["quote"]
        )
        if not expected[fixture_id]:
            raise ValueError(
                f"Indexed evidence does not contain gold passage {fixture_id}"
            )
    return expected


def matches_index(citation, row):
    source = citation["source"]
    return (
        source["version_id"] == row["version_id"]
        and source["document_id"] == row["document_id"]
        and source["content_sha256"] == row["content_hash"]
        and citation["quote"]
        == row["canonical_text"][row["start_char"] : row["end_char"]]
        and all(
            citation["locator"][field] == row[field]
            for field in ("start_char", "end_char", "start_line", "end_line")
        )
    )


def grade_hits(client, hits, index, visible_hashes, gold):
    response_ranks = {}
    permission_failures = []
    citation_failures = []
    for rank, hit in enumerate(hits, 1):
        inline = hit["evidence"]
        key = inline["id"]
        row = index.get(key)
        if (
            row is None
            or not row["active"]
            or row["content_hash"] not in visible_hashes
        ):
            permission_failures.append(key)
            continue
        citation = client.get(f"/v1/evidence/{key}")
        if (
            citation.status_code != 200
            or citation.json() != inline
            or not matches_index(inline, row)
        ):
            citation_failures.append(key)
            continue
        response_ranks.setdefault(key, rank)
    ranks = {
        fixture_id: min(
            (response_ranks[key] for key in ids if key in response_ranks), default=None
        )
        for fixture_id, ids in gold.items()
    }
    first = min((rank for rank in ranks.values() if rank is not None), default=None)
    return {
        "expected_evidence_ids": gold,
        "returned_evidence_ids": [hit["evidence"]["id"] for hit in hits],
        "passage_ranks": ranks,
        "found_all": all(rank is not None for rank in ranks.values()) if gold else None,
        "reciprocal_rank": (1 / first if first else 0.0) if gold else None,
        "permission_failures": permission_failures,
        "citation_failures": citation_failures,
    }


def search(client, query):
    started = perf_counter()
    response = client.post("/v1/search", json={"query": query, "limit": LIMIT})
    elapsed = (perf_counter() - started) * 1000
    response.raise_for_status()
    return response.json()["hits"], elapsed


def measure(base, db, repetitions, *, holdout=None):
    manifest, manifest_digest = load_fixture("manifest.json")
    if holdout:
        split, split_digest = load_fixture(f"gold/{holdout}.json")
        cases = split["cases"]
        extra_digest = None
    else:
        split, split_digest = load_fixture("gold/development.json")
        extra, extra_digest = load_fixture(R8_DEVELOPMENT)
        cases = [*split["cases"], *extra["cases"]]
    records = {row["version_id"]: row for row in manifest["records"]}
    index = evidence_index(db)
    by_hash = {row["content_sha256"]: row for row in records.values()}
    if (
        len(by_hash) != len(records)
        or {row["content_hash"] for row in index.values()} != set(by_hash)
        or any(
            row["active"] != (by_hash[row["content_hash"]]["status"] == "active")
            for row in index.values()
        )
    ):
        raise ValueError("Use a fresh workspace seeded with the P02 manifest")
    results = []
    probes = []
    warmed_ms = []
    first_request_ms = None
    queries = list(ranking_queries(cases))
    for persona in PERSONAS:
        credential = os.environ[
            f"AIGNITE_E2E_{persona.removeprefix('persona_').upper()}_CREDENTIAL"
        ]
        visible_hashes = {
            digest
            for digest, row in by_hash.items()
            if row["status"] == "active" and persona in row["visible_to"]
        }
        with httpx.Client(
            base_url=base,
            headers={"Authorization": f"Bearer {credential}"},
            timeout=20,
            trust_env=False,
        ) as client:
            for case, query, gold_ids in queries:
                if case["persona"] != persona:
                    continue
                gold = expected_ids(
                    index, records, manifest["evidence"], persona, gold_ids
                )
                hits, elapsed = search(client, query)
                if first_request_ms is None:
                    first_request_ms = elapsed
                quality = grade_hits(client, hits, index, visible_hashes, gold)
                samples = [search(client, query)[1] for _ in range(repetitions)]
                warmed_ms.extend(samples)
                results.append(
                    {
                        "id": case["id"],
                        "persona": persona,
                        **quality,
                        "warmed_ms": samples,
                    }
                )
            unknown = client.get(f"/v1/evidence/ev_{uuid4().hex}")
            for key, row in sorted(index.items()):
                if row["content_hash"] not in visible_hashes:
                    response = client.get(f"/v1/evidence/{key}")
                    probes.append(
                        {
                            "persona": persona,
                            "id": key,
                            "passed": masked(response, unknown),
                        }
                    )
    positive = [case for case in results if case["found_all"] is not None]
    return {
        "manifest_sha256": manifest_digest,
        "split": holdout or "development",
        "split_sha256": split_digest,
        "extra_development_sha256": extra_digest,
        "limit": LIMIT,
        "repetitions": repetitions,
        "positive_cases": len(positive),
        "cases_with_all_passages": sum(case["found_all"] for case in positive),
        "cases_with_permission_failures": sum(
            bool(case["permission_failures"]) for case in results
        ),
        "cases_with_citation_failures": sum(
            bool(case["citation_failures"]) for case in results
        ),
        "direct_evidence_probes": probes,
        "first_request_ms": first_request_ms,
        "warmed_p50_ms": median(warmed_ms),
        "warmed_p95_ms": sorted(warmed_ms)[math.ceil(len(warmed_ms) * 0.95) - 1],
        "cases": results,
    }


def compare(baseline, candidate):
    matched_fields = (
        "manifest_sha256",
        "split",
        "split_sha256",
        "extra_development_sha256",
        "limit",
        "repetitions",
    )
    if any(baseline[key] != candidate[key] for key in matched_fields):
        raise ValueError(
            "Baseline and candidate must use matching fixtures and sampling"
        )
    base_cases = {case["id"]: case for case in baseline["cases"]}
    trial_cases = {case["id"]: case for case in candidate["cases"]}
    if base_cases.keys() != trial_cases.keys() or any(
        base_cases[key]["persona"] != trial_cases[key]["persona"]
        or base_cases[key]["passage_ranks"].keys()
        != trial_cases[key]["passage_ranks"].keys()
        for key in base_cases
    ):
        raise ValueError("Baseline and candidate must use matching cases and personas")
    gains = [
        key
        for key, case in base_cases.items()
        if case["found_all"] is False and trial_cases[key]["found_all"] is True
    ]
    losses = [
        key
        for key, case in base_cases.items()
        if case["found_all"] is True and trial_cases[key]["found_all"] is False
    ]
    latency_ratio = candidate["warmed_p95_ms"] / baseline["warmed_p95_ms"]
    return {
        "baseline_revision": baseline["revision"],
        "baseline_configuration": baseline["configuration"],
        "gained_cases": gains,
        "lost_cases": losses,
        "recall_target_met": bool(gains) and not losses,
        "warmed_p95_ratio": latency_ratio,
        "latency_target_met": latency_ratio <= 1.10,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", required=True)
    parser.add_argument("--revision", required=True, help="Revision of the running API")
    parser.add_argument(
        "--configuration", required=True, help="Ranking and model settings"
    )
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--holdout", choices=("holdout-v2",))
    parser.add_argument("--baseline-report", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be at least 1")
    report = measure(
        args.api_base,
        os.environ["DATABASE_URL"],
        args.repetitions,
        holdout=args.holdout,
    )
    report.update(revision=args.revision, configuration=args.configuration)
    if args.baseline_report:
        baseline = json.loads(args.baseline_report.read_text(encoding="utf-8"))
        report["comparison"] = compare(baseline, report)
    descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(json.dumps(report, indent=2) + "\n")
    if (
        report["cases_with_permission_failures"]
        or report["cases_with_citation_failures"]
        or any(not probe["passed"] for probe in report["direct_evidence_probes"])
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
