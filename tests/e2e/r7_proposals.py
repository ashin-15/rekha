"""Measure R7 on a frozen development sample and check live browser review."""

import argparse
import json
import os
import shutil
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import monotonic, sleep

import psycopg
from p05_workspace import close_citation, connect, import_file, open_citation
from p07b_impact import lookup, submit
from p08b_findings import all_findings, inspect
from playwright.sync_api import expect, sync_playwright

SAMPLE = Path(__file__).resolve().parents[2] / "fixtures/r7"
LABEL_HASH = "2b37ba1047bca0a5e41f64188054e3259eee53fea7175239c70a03f174714252"
PREFIX = "/api/workspace/"
CHANGE = {
    "change": "Rotate the signing keys",
    "environment": "production",
    "as_of": "2026-11-23T10:00:00Z",
    "max_depth": 1,
}
DUPLICATE_FILES = ("02-duplicate-a.md", "03-duplicate-b.md")
CONTENT_HASH = "2e3f7292cf267837b8115d5d52cba31bf6d30a28a1bd5a3f1913745719341fc1"


def worker(args):
    started = monotonic()
    subprocess.run(
        [args.api_python, "-m", "p03.worker", "--once"],
        cwd=args.api_dir,
        check=True,
        timeout=300,
    )
    return round((monotonic() - started) * 1000)


def metrics(args):
    result = subprocess.run(
        [args.api_python, "-m", "p06.proposals", "--metrics"],
        cwd=args.api_dir,
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    return json.loads(result.stdout)


def upload(page, args, name, contents):
    with page.expect_response(f"**{PREFIX}ingestions") as observed:
        job = import_file(
            page,
            {"name": name, "mimeType": "text/markdown", "buffer": contents},
            name.removesuffix(".md"),
        )
    assert observed.value.status == 202
    elapsed = worker(args)
    expect(job.get_by_role("status")).to_contain_text("Import complete", timeout=20_000)
    return elapsed


def browser_impact(page, root_name, dependent=None, evidence_ids=()):
    page.get_by_role("button", name="Impact Studio").click()
    entities = lookup(page, root_name)
    roots = [entity for entity in entities if entity["name"] == root_name]
    if not roots:
        assert dependent is None
        expect(page.get_by_text("No matching entities.")).to_be_visible()
        return
    [root] = roots
    page.get_by_label("Changed entity").select_option(root["id"])
    result = submit(page, CHANGE)
    if dependent is None:
        assert result["paths"] == [], result
        expect(page.locator(".impact-path")).to_have_count(0)
        return
    [path] = result["paths"]
    names = {entity["id"]: entity["name"] for entity in result["entities"]}
    assert [names[id_] for id_ in path["entity_ids"]] == [root_name, dependent]
    [edge] = [edge for edge in result["edges"] if edge["id"] in path["edge_ids"]]
    if evidence_ids:
        assert sorted(edge["evidence_ids"]) == sorted(evidence_ids)
    expect(
        page.get_by_role("heading", name=f"Direct path to {dependent}")
    ).to_be_visible()
    paths = page.locator(".impact-path")
    for button in paths.get_by_role("button", name="Open dependency evidence").all():
        with page.expect_response(f"**{PREFIX}evidence/*") as observed:
            dialog = open_citation(page, button)
        assert observed.value.ok
        citation = observed.value.json()
        assert citation["id"] in edge["evidence_ids"]
        expect(dialog.locator("blockquote")).to_have_text(citation["quote"])
        close_citation(page, dialog, button)
    return edge


def findings(page, status="open"):
    button = page.get_by_role("button", name="Knowledge Health", exact=True)
    section = page.get_by_role("region", name="Documentation findings")
    if not section.is_visible():
        with page.expect_response(f"**{PREFIX}issues?*"):
            button.click()
    results = all_findings(section, "edge_review", status)
    return section, results


def get_json(page, base, path, credential):
    response = page.request.get(
        f"{base}{PREFIX}{path}", headers={"Authorization": f"Bearer {credential}"}
    )
    assert response.ok, (path, response.status)
    return response.json()


def grade(page, args, credential, labels, items, db):
    # Open proposals deliberately do not enter the entity API. Read their
    # endpoint labels from the stored assertions while grading the browser rows.
    names = dict(
        db.execute(
            """
        SELECT from_entity->>'id', from_entity->>'name'
        FROM graph_assertions WHERE model_proposal
        UNION
        SELECT to_entity->>'id', to_entity->>'name'
        FROM graph_assertions WHERE model_proposal
        """
        ).fetchall()
    )
    by_hash = {
        sha256((SAMPLE / row["file"]).read_bytes()).hexdigest(): row for row in labels
    }
    results = []
    for issue in items:
        edge = issue["edge"]
        assert issue["review_status"] == edge["review_status"] == "open"
        [citation] = edge["evidence_ids"]
        evidence = get_json(page, args.base, f"evidence/{citation}", credential)
        data = by_hash[evidence["source"]["content_sha256"]]
        actual = {
            "from": names[edge["from_entity_id"]],
            "relation": edge["relation"],
            "to": names[edge["to_entity_id"]],
            "environment": edge["scope"]["environment"],
        }
        locator = evidence["locator"]
        text = (SAMPLE / data["file"]).read_text()
        exact = text[locator["start_char"] : locator["end_char"]] == evidence["quote"]
        assert exact, evidence
        results.append(
            {
                "issue_id": issue["id"],
                "file": data["file"],
                "evidence": evidence,
                "edge": actual,
                "supported": actual == data["expected_edge"]
                and evidence["quote"] == data["quote"],
            }
        )
    return results


def review(page, row, decision):
    section, items = findings(page)
    index = next(i for i, issue in enumerate(items) if issue["id"] == row["issue_id"])
    issue = items[index]
    article = section.get_by_role("article").nth(index)
    for endpoint in (row["edge"]["from"], row["edge"]["to"]):
        expect(article.get_by_role("heading", level=3)).to_contain_text(endpoint)
    citation = row["evidence"]
    inspect(page, article, [citation["id"]])
    trigger = article.get_by_role("button", name="Open citation", exact=False)
    dialog = open_citation(page, trigger)
    expect(dialog.locator("blockquote")).to_have_text(citation["quote"])
    expect(
        dialog.get_by_text(citation["source"]["version_id"], exact=True)
    ).to_be_visible()
    close_citation(page, dialog, trigger)
    article.get_by_label("Decision (required)").select_option(decision)
    article.get_by_label("Reason (required)").fill(
        "Matches the frozen synthetic source label."
        if decision == "accept"
        else "Excluded for this synthetic review exercise. See the development labels for grading."
    )
    with page.expect_response(f"**{PREFIX}issues/{issue['id']}/reviews") as observed:
        article.get_by_role("button", name="Record review").click()
    assert observed.value.status == 201
    assert observed.value.json()["decision"] == decision
    expect(section.get_by_role("status").first).to_contain_text("Review recorded.")


def assert_masked(page, base, credential, citation):
    headers = {"Authorization": f"Bearer {credential}"}
    responses = [
        page.request.get(f"{base}{PREFIX}evidence/{id_}", headers=headers)
        for id_ in (citation, "ev_unknown")
    ]
    assert [response.status for response in responses] == [404, 404]
    errors = [
        {key: value for key, value in response.json().items() if key != "request_id"}
        for response in responses
    ]
    assert errors[0] == errors[1]


def source_grant(db, row, allowed):
    document = row["evidence"]["source"]["document_id"]
    if allowed:
        db.execute(
            "INSERT INTO document_grants (document_id, principal_id) VALUES (%s, 'support')",
            (document,),
        )
    else:
        db.execute(
            "DELETE FROM document_grants WHERE document_id = %s AND principal_id = 'support'",
            (document,),
        )


def delete_source(page, args, row):
    # The impact view now has exactly one remaining supporting passage.
    source = row["evidence"]["source"]
    trigger = page.locator(".impact-path").get_by_role(
        "button", name="Open dependency evidence"
    )
    expect(trigger).to_have_count(1)
    dialog = open_citation(page, trigger)
    dialog.get_by_role("button", name="Delete this source").click()
    with page.expect_response(
        f"**{PREFIX}documents/{source['document_id']}"
    ) as observed:
        page.get_by_role("dialog", name="Delete source?").get_by_role(
            "button", name="Delete source", exact=True
        ).click()
    assert observed.value.status == 202
    worker(args)
    expect(
        page.get_by_role("region", name="Source cleanup").get_by_role("status")
    ).to_have_text("Cleanup complete")


def candidate_scenario(args, eng, sup, engineering, support, db, labels, graded):
    duplicates = [
        row
        for name in DUPLICATE_FILES
        for row in graded
        if row["file"] == name and row["supported"]
    ]
    assert len(duplicates) == len(DUPLICATE_FILES), (
        "Candidate needs two independently supported proposals for this test"
    )
    [first, second] = duplicates
    fern, willow = first["edge"]["from"], first["edge"]["to"]
    browser_impact(eng, willow)
    assert not findings(sup)[1]
    browser_impact(sup, willow)
    for row in duplicates:
        assert_masked(sup, args.base, support, row["evidence"]["id"])

    review(eng, first, "accept")
    browser_impact(eng, willow, fern, [first["evidence"]["id"]])
    review(eng, second, "accept")
    browser_impact(eng, willow, fern, [row["evidence"]["id"] for row in duplicates])

    source_grant(db, first, True)
    browser_impact(sup, willow, fern, [first["evidence"]["id"]])
    assert_masked(sup, args.base, support, second["evidence"]["id"])
    source_grant(db, first, False)
    browser_impact(sup, willow)
    assert_masked(sup, args.base, support, first["evidence"]["id"])

    upload(eng, args, first["file"], b"# Replacement\n\nThe former notes have moved.\n")
    browser_impact(eng, willow, fern, [second["evidence"]["id"]])
    delete_source(eng, args, second)
    browser_impact(eng, willow)
    upload(eng, args, second["file"], (SAMPLE / second["file"]).read_bytes())
    _, items = findings(eng)
    replay = grade(eng, args, engineering, labels, items, db)
    [rejected] = [
        row for row in replay if row["file"] == second["file"] and row["supported"]
    ]
    assert rejected["issue_id"] != second["issue_id"]
    browser_impact(eng, willow)
    review(eng, rejected, "reject")
    assert rejected["issue_id"] in {item["id"] for item in findings(eng, "rejected")[1]}
    browser_impact(eng, willow)
    return {"accepts": 2, "rejects": 1, "opened_review_drawers": 3}


def candidate_ready(args, expected):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        data = metrics(args)
        if len(data["jobs"]) == expected and all(
            row["state"] in {"succeeded", "failed", "skipped"} for row in data["jobs"]
        ):
            return data
        worker(args)
        sleep(0.1)
    raise AssertionError(
        "Candidate did not return a terminal metric row for every source"
    )


def summarize(graded):
    supported = [row for row in graded if row["supported"]]
    identity = {tuple(row["edge"].values()) for row in supported}
    return {
        "supported_proposals": len(supported),
        "supported_unique_new_edges": len(identity),
        "false_proposals": len(graded) - len(supported),
    }


def run(args, engineering, support, labels, db):
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(
            executable_path=shutil.which("chromium"), headless=True
        ) as browser,
    ):
        eng = browser.new_page(viewport={"width": 1120, "height": 920})
        eng.goto(args.base, wait_until="networkidle")
        connect(eng, engineering)
        timings = {
            row["file"]: upload(
                eng, args, row["file"], (SAMPLE / row["file"]).read_bytes()
            )
            for row in labels
        }
        first = labels[0]["expected_edge"]
        assert (
            browser_impact(eng, first["to"], first["from"])["relation"]
            == first["relation"]
        )
        report = {
            "mode": args.mode,
            "development_label_sha256": LABEL_HASH,
            "eligible_sources": len(labels),
            "worker_once_wall_ms": timings,
            "worker_once_wall_median_ms": median(timings.values()),
        }
        if args.mode == "baseline":
            assert not findings(eng)[1]
            for row in labels[1:]:
                if edge := row["expected_edge"]:
                    browser_impact(eng, edge["to"])
            report["supported_unique_edges"] = 1
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            return

        telemetry = candidate_ready(args, len(labels))
        for row in telemetry["jobs"]:
            assert row["attempts"] >= 1
        _, items = findings(eng)
        graded = grade(eng, args, engineering, labels, items, db)
        report.update(telemetry=telemetry, proposals=graded, summary=summarize(graded))
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        assert all(row["state"] == "succeeded" for row in telemetry["jobs"]), telemetry
        assert all(
            type(call["prompt_eval_count"]) is int and type(call["eval_count"]) is int
            for row in telemetry["jobs"]
            for call in row["calls"]
        ), telemetry
        assert (
            Counter(row["file"] for row in graded if row["supported"])["01-baseline.md"]
            == 0
        )
        sup = browser.new_page(viewport={"width": 1120, "height": 920})
        sup.goto(args.base, wait_until="networkidle")
        connect(sup, support)
        report["scripted_review_effort"] = candidate_scenario(
            args, eng, sup, engineering, support, db, labels, graded
        )
        args.output.write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("baseline", "candidate"))
    parser.add_argument("--base", required=True)
    parser.add_argument("--api-dir", type=Path, required=True)
    parser.add_argument("--api-python", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.base = args.base.rstrip("/")
    frozen = (SAMPLE / "development.json").read_bytes()
    assert sha256(frozen).hexdigest() == LABEL_HASH
    labels = json.loads(frozen)["labels"]
    assert (
        sha256(
            b"".join((SAMPLE / row["file"]).read_bytes() for row in labels)
        ).hexdigest()
        == CONTENT_HASH
    )
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        [existing] = db.execute("SELECT count(*) FROM documents").fetchone()
        assert existing == 0, "Use a fresh disposable database"
        run(
            args,
            os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
            os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
            labels,
            db,
        )
    print(f"R7 {args.mode} passed. Recorded measurements in {args.output}.")


if __name__ == "__main__":
    main()
