"""Summarize two sequential runs of the frozen P10 grader and API usage logs."""

import argparse
import json
from collections import Counter
from math import ceil
from pathlib import Path

MODES = ("retrieval-only", "graph-assisted")
FIXTURES = Path(__file__).resolve().parents[3] / "fixtures/p02/gold"
METRIC_MARKER = "p10_model "


def distribution(values):
    if not values:
        return None
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "min": ordered[0],
        "p50": ordered[ceil(len(ordered) * 0.50) - 1],
        "p95": ordered[ceil(len(ordered) * 0.95) - 1],
        "max": ordered[-1],
    }


def load_arm(directory, mode, gold):
    grade = json.loads((directory / f"{mode}.json").read_text())
    if grade["holdout"] != "holdout-v2":
        raise ValueError("Expected the frozen holdout-v2 grader output")
    cases = grade["cases"]
    if [case["id"] for case in cases] != list(gold):
        raise ValueError("Grader case order does not match the frozen evaluation")
    answers = [
        case for case in cases if gold[case["id"]]["operation_id"] == "answerQuestion"
    ]
    log = (directory / f"{mode}.log").read_text().splitlines()
    usage = [
        json.loads(line.partition(METRIC_MARKER)[2])
        for line in log
        if METRIC_MARKER in line
    ]
    if len(answers) != len(usage) or any(row["mode"] != mode for row in usage):
        raise ValueError(f"{mode} logs must contain one row per graded question")
    configurations = {
        (row["model"], row["prompt_version"], row.get("qualification_version"))
        for row in usage
    }
    if len(configurations) != 1:
        raise ValueError(f"{mode} used more than one model configuration")
    for case, row in zip(answers, usage, strict=True):
        case["model_usage"] = row
    return cases, grade["direct_evidence_probes"]


def score(cases):
    return {
        "passed": sum(case["passed"] for case in cases),
        "cases": len(cases),
        "supported_claims": sum(case.get("supported", 0) for case in cases),
        "claims": sum(case.get("claims", 0) for case in cases),
        "broken_citations": sum(len(case.get("broken", [])) for case in cases),
        "citations": sum(case.get("citations", 0) for case in cases),
        "permission_leak_cases": sum(
            bool(case.get("permission_failures")) for case in cases
        ),
    }


def summarize(cases, probes, gold):
    answers = [case for case in cases if "model_usage" in case]
    abstentions = [
        case
        for case in answers
        if gold[case["id"]]["expected"].get("status") == "abstained"
    ]
    outcomes = Counter(case["model_usage"]["outcome"] for case in answers)
    measured = [
        case
        for case in answers
        if all(
            case["model_usage"].get(key, 0) > 0
            for key in ("prompt_eval_count", "eval_count")
        )
    ]
    usable = [
        case
        for case in measured
        if case["model_usage"]["outcome"] in ("answered", "model_abstention")
    ]
    return {
        "full_suite": score(cases),
        "holdout_suite": score([case for case in cases if case["split"] == "holdout"]),
        "questions": score(answers),
        "holdout_questions": score(
            [case for case in answers if case["split"] == "holdout"]
        ),
        "strict_abstentions": {
            "passed": sum(case["passed"] for case in abstentions),
            "cases": len(abstentions),
        },
        "g4_insufficient_evidence_cases": {
            "passed": sum(
                case["passed"]
                for case in abstentions
                if case["category"] == "insufficient_evidence"
            ),
            "cases": sum(
                case["category"] == "insufficient_evidence" for case in abstentions
            ),
        },
        "masked_direct_probes": {
            "passed": sum(probe["passed"] for probe in probes),
            "cases": len(probes),
        },
        "model_outcomes": outcomes,
        "calls_with_provider_counts": len(measured),
        "usable_calls_with_provider_counts": len(usable),
        "model": answers[0]["model_usage"]["model"],
        "prompt_version": answers[0]["model_usage"]["prompt_version"],
        "qualification_version": answers[0]["model_usage"].get("qualification_version"),
        "graph_augmented_questions": sum(
            case["model_usage"].get("graph_passages", 0) > 0 for case in answers
        ),
        "tokens_and_latency_on_measured_calls": {
            key: distribution(
                [
                    case["model_usage"][key]
                    for case in measured
                    if key in case["model_usage"]
                ]
            )
            for key in (
                "prompt_eval_count",
                "prompt_eval_cached_count",
                "eval_count",
                "backend_ms",
                "total_duration",
                "load_duration",
            )
        }
        | {"http_ms": distribution([case["http_ms"] for case in measured])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    gold = {
        case["id"]: case
        for split in ("development", "holdout-v2")
        for case in json.loads((FIXTURES / f"{split}.json").read_text())["cases"]
    }
    left, left_probes = load_arm(args.directory, MODES[0], gold)
    right, right_probes = load_arm(args.directory, MODES[1], gold)
    arms = {
        MODES[0]: summarize(left, left_probes, gold),
        MODES[1]: summarize(right, right_probes, gold),
    }
    if any(
        arms[MODES[0]][key] != arms[MODES[1]][key]
        for key in ("model", "prompt_version", "qualification_version")
    ):
        raise ValueError("The experiment arms used different model configurations")
    disagreements = [
        {
            "id": a["id"],
            "split": a["split"],
            "category": a["category"],
            "arms": {
                mode: {
                    key: case[key]
                    for key in ("passed", "status", "reason", "gold_covered")
                    if key in case
                }
                for mode, case in zip(MODES, (a, b), strict=True)
            },
            "different_claims": a.get("answer_claims") != b.get("answer_claims"),
        }
        for a, b in zip(left, right, strict=True)
        if any(
            a.get(key) != b.get(key)
            for key in ("passed", "status", "reason", "gold_covered", "answer_claims")
        )
    ]
    private = args.directory / "case-disagreements.json"
    private.write_text(json.dumps(disagreements, indent=2) + "\n")
    paired = {}
    for split in ("all", "development", "holdout"):
        pairs = [
            (a, b)
            for a, b in zip(left, right, strict=True)
            if ("model_usage" in a and (split == "all" or a["split"] == split))
        ]
        paired[split] = {
            "both_pass": sum(a["passed"] and b["passed"] for a, b in pairs),
            "both_fail": sum(not a["passed"] and not b["passed"] for a, b in pairs),
            "retrieval_only_pass": sum(
                a["passed"] and not b["passed"] for a, b in pairs
            ),
            "graph_assisted_only_pass": sum(
                b["passed"] and not a["passed"] for a, b in pairs
            ),
            "different_selections": sum(
                a.get("answer_claims") != b.get("answer_claims") for a, b in pairs
            ),
        }
    print(json.dumps({"arms": arms, "paired_questions": paired}, indent=2))


if __name__ == "__main__":
    main()
