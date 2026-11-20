"""Time the extractive baseline on two passes through development questions."""

import argparse
import json
import os
import platform
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx

DEVELOPMENT = Path(__file__).resolve().parents[2] / "fixtures/p02/gold/development.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--hardware", required=True, help="CPU and host used for the run"
    )
    parser.add_argument(
        "--candidate", required=True, help="Revision running on the API"
    )
    args = parser.parse_args()
    cases = [
        case
        for case in json.loads(DEVELOPMENT.read_text(encoding="utf-8"))["cases"]
        if case["operation_id"] == "answerQuestion"
    ]
    credentials = {
        "persona_engineering": os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
        "persona_support": os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
    }
    samples = []
    with httpx.Client(base_url=args.api_base, timeout=20, trust_env=False) as client:
        for round_number in (1, 2):
            for case in cases:
                headers = {"Authorization": f"Bearer {credentials[case['persona']]}"}
                started = perf_counter()
                response = client.post(
                    "/v1/questions", json=case["request"], headers=headers
                )
                elapsed_ms = (perf_counter() - started) * 1000
                response.raise_for_status()
                status = response.json()["status"]
                expected = case["expected"]["status"]
                if status != expected:
                    raise RuntimeError(
                        f"{case['id']}: expected {expected}, got {status}"
                    )
                samples.append(
                    {
                        "round": round_number,
                        "case": case["id"],
                        "status": status,
                        "elapsed_ms": elapsed_ms,
                    }
                )

    if len(samples) < 20:
        raise RuntimeError(f"G5 requires at least 20 samples, got {len(samples)}")
    timings = sorted(sample["elapsed_ms"] for sample in samples)
    print(
        json.dumps(
            {
                "candidate": args.candidate,
                "hardware": args.hardware,
                "platform": platform.system(),
                "baseline": "deterministic extractive answerer",
                "token_usage": None,
                "token_usage_reason": "No model call or token meter in this baseline.",
                "measurement": "POST /v1/questions through response body receipt",
                "requests": len(samples),
                "unique_questions": len(cases),
                "outcomes": Counter(sample["status"] for sample in samples),
                "median_ms": median(timings),
                "p95_ms": timings[ceil(len(timings) * 0.95) - 1],
                "max_ms": timings[-1],
                "samples": samples,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
