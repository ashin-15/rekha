"""Verify the live WebDAV connector with a fresh disposable workspace and fixture."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from time import monotonic, sleep

import psycopg
from p05_workspace import (
    close_citation,
    connect,
    open_citation,
    search,
    submit_origin_search,
)
from p07b_impact import lookup, submit
from playwright.sync_api import expect, sync_playwright

NAME = "r6-beacon.md"
QUERY = "Connector Beacon"
ROOT = "Production Connector Relay"
DEPENDENCY = f"Production Connector Beacon depends on {ROOT} for tokens."
EDIT = "Production Connector Beacon uses a synthetic sapphire rotation window."
REPLACEMENT = f"# Synthetic R6 Connector Beacon\n\n{DEPENDENCY}\n\n{EDIT}\n"
PREFIX = "/api/workspace/"
SYNC_TIMEOUT = 40


@contextmanager
def service(command, cwd):
    with subprocess.Popen(command, cwd=cwd) as process:
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def browser_search(page):
    with page.expect_response(f"**{PREFIX}search") as observed:
        region = search(page, QUERY)
    response = observed.value
    assert response.ok, response.status
    hits = response.json()["hits"]
    suffix = "match" if len(hits) == 1 else "matches"
    expect(region.locator(".results-header > span")).to_have_text(
        f"{len(hits)} {suffix}"
    )
    return region, [hit["evidence"] for hit in hits]


def wait_for_search(page, marker, clock):
    while monotonic() - clock < SYNC_TIMEOUT:
        region, evidence = browser_search(page)
        if match := next((item for item in evidence if marker in item["quote"]), None):
            expect(region.get_by_text(marker, exact=False).first).to_be_visible()
            return region, match, round((monotonic() - clock) * 1000)
        sleep(0.1)
    raise AssertionError(f"Expected updated search results for {marker!r}")


def check_citation(page, region, evidence):
    trigger = (
        region.locator(".hit").filter(has_text=evidence["quote"]).get_by_role("button")
    )
    with page.expect_response(f"**{PREFIX}evidence/{evidence['id']}") as observed:
        dialog = open_citation(page, trigger)
    assert observed.value.ok
    citation = observed.value.json()
    for field in ("id", "quote", "locator", "source"):
        assert citation[field] == evidence[field], field
    expect(dialog.locator("blockquote")).to_have_text(evidence["quote"])
    expect(
        dialog.get_by_text(evidence["source"]["version_id"], exact=True)
    ).to_be_visible()
    close_citation(page, dialog, trigger)


def check_graph(page, evidence):
    page.get_by_role("button", name="Impact Studio").click()
    [root] = [entity for entity in lookup(page, ROOT) if entity["name"] == ROOT]
    page.get_by_label("Changed entity").select_option(root["id"])
    result = submit(
        page,
        {
            "change": "Rotate relay tokens",
            "environment": "production",
            "as_of": "2026-11-23T10:00:00Z",
            "max_depth": 1,
        },
    )
    [edge] = [edge for edge in result["edges"] if edge["relation"] == "depends_on"]
    expect(
        page.get_by_role("heading", name="Direct path to Production Connector Beacon")
    ).to_be_visible()
    page.get_by_text("View dependency map", exact=True).click()
    graph = page.get_by_role("figure").filter(has_text="Dependency graph")
    expect(
        graph.get_by_role("button", name="Direct · Hop 1 Production Connector Beacon")
    ).to_be_visible()
    trigger = page.locator(".impact-path").get_by_role(
        "button", name="Open dependency evidence"
    )
    with page.expect_response(f"**{PREFIX}evidence/*") as observed:
        dialog = open_citation(page, trigger)
    citation = observed.value.json()
    assert citation["id"] in edge["evidence_ids"]
    assert citation["source"]["version_id"] == evidence["source"]["version_id"]
    assert DEPENDENCY in citation["quote"]
    expect(dialog.locator("blockquote")).to_have_text(citation["quote"])
    close_citation(page, dialog, trigger)
    return root["id"], citation


def check_absent_search(region, evidence):
    assert not evidence, evidence
    expect(
        region.get_by_role("button", name="Open citation", exact=False)
    ).to_have_count(0)


def check_denied(page, args, credential, root, citations):
    page.get_by_role("button", name="Impact Studio").click()
    assert lookup(page, ROOT) == []
    expect(page.get_by_text("No matching entities.")).to_be_visible()
    expect(
        page.get_by_role("figure").filter(has_text="Dependency graph")
    ).to_have_count(0)
    headers = {"Authorization": f"Bearer {credential}"}
    unknown_citation = page.request.get(
        f"{args.base}{PREFIX}evidence/ev_unknown", headers=headers
    )
    assert unknown_citation.status == 404
    for citation in citations:
        response = page.request.get(
            f"{args.base}{PREFIX}evidence/{citation['id']}", headers=headers
        )
        assert response.status == 404
        assert masked(response) == masked(unknown_citation)
    expected_graph = page.request.get(
        f"{args.api_base}/v1/entities/ent_unknown/graph", headers=headers
    )
    assert expected_graph.status == 404
    graph = page.request.get(
        f"{args.api_base}/v1/entities/{root}/graph", headers=headers
    )
    assert graph.status == 404
    assert masked(graph) == masked(expected_graph)
    impact = page.request.post(
        f"{args.base}{PREFIX}impact-analyses",
        headers=headers,
        data={
            "root_entity_id": root,
            "change": "Rotate relay tokens",
            "environment": "production",
            "as_of": "2026-11-23T10:00:00Z",
        },
    )
    assert impact.status == 404


def masked(response):
    return {key: value for key, value in response.json().items() if key != "request_id"}


def wait_for(predicate, label, process=None):
    deadline = monotonic() + SYNC_TIMEOUT
    while monotonic() < deadline:
        if process is not None:
            assert process.poll() is None, (
                f"Connector exited with status {process.returncode}"
            )
        if predicate():
            return
        sleep(0.1)
    raise AssertionError(f"Timed out waiting for {label}")


def run(args, engineering, support, db):
    connector = [args.api_python, "-m", "p03.webdav"]
    worker = [args.api_python, "-m", "p03.worker"]
    fixture = [
        sys.executable,
        str(Path(__file__).with_name("r6_webdav_fixture.py")),
        "--root",
        str(args.fixture_root),
    ]
    measurements = {}

    def mutate(*operation):
        subprocess.run([*fixture, *operation], check=True, timeout=10)
        return monotonic()

    def sync():
        subprocess.run(connector, cwd=args.api_dir, check=True, timeout=SYNC_TIMEOUT)

    def version_count(document):
        return db.execute(
            "SELECT count(*) FROM source_versions WHERE document_id = %s", (document,)
        ).fetchone()[0]

    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(
            executable_path=shutil.which("chromium"), headless=True
        ) as browser,
    ):
        eng = browser.new_page(viewport={"width": 960, "height": 900})
        sup = browser.new_page(viewport={"width": 960, "height": 900})
        for page, credential in ((eng, engineering), (sup, support)):
            page.goto(args.base, wait_until="networkidle")
            connect(page, credential)
            check_absent_search(*browser_search(page))

        with service(worker, args.api_dir):
            initial_clock = monotonic()
            sync()
            region, before, measurements["initial_pass_to_search_ms"] = wait_for_search(
                eng, DEPENDENCY, initial_clock
            )
            check_citation(eng, region, before)
            _, filtered = submit_origin_search(eng, QUERY, "markdown_upload")
            assert before in [hit["evidence"] for hit in filtered]
            eng.get_by_label("Source origin").select_option("")
            root, graph_before = check_graph(eng, before)
            check_absent_search(*browser_search(sup))
            check_denied(sup, args, support, root, (before, graph_before))
            document = before["source"]["document_id"]

            clock = mutate("edit", NAME, REPLACEMENT)
            sync()
            region, active, measurements["content_edit_to_search_ms"] = wait_for_search(
                eng, EDIT, clock
            )
            assert active["source"]["document_id"] == document
            assert active["source"]["version_id"] != before["source"]["version_id"]
            assert (
                active["source"]["content_sha256"]
                == sha256(REPLACEMENT.encode()).hexdigest()
            )
            check_citation(eng, region, active)
            updated_root, graph_active = check_graph(eng, active)
            assert updated_root == root
            response = eng.request.get(
                f"{args.base}{PREFIX}evidence/{before['id']}",
                headers={"Authorization": f"Bearer {engineering}"},
            )
            assert response.status == 404

            clock = mutate("grant", "support", NAME)
            sync()
            region, shared, measurements["permission_grant_to_search_ms"] = (
                wait_for_search(sup, EDIT, clock)
            )
            assert shared == active
            check_citation(sup, region, shared)
            assert check_graph(sup, shared)[0] == root
            clock = mutate("revoke", "support", NAME)
            sync()
            check_absent_search(*browser_search(sup))
            measurements["permission_revoke_to_search_ms"] = round(
                (monotonic() - clock) * 1000
            )
            check_denied(sup, args, support, root, (shared, graph_active))
            assert active in browser_search(eng)[1]
            assert version_count(document) == 2
            mutate("grant", "support", NAME)
            sync()
            assert active in browser_search(sup)[1]

        # Let the connector commit ingestion with the worker stopped, then interrupt it
        # before completion and restart both processes with the same DB and storage.
        recovered_text = REPLACEMENT.replace("sapphire", "copper")
        mutate("edit", NAME, recovered_text)
        with service(
            [*connector, "--interval-seconds", "300"], args.api_dir
        ) as running:
            wait_for(
                lambda: version_count(document) == 3,
                "a queued connector version",
                running,
            )
            for page, credential in ((eng, engineering), (sup, support)):
                check_absent_search(*browser_search(page))
                check_denied(page, args, credential, root, (active, graph_active))
        sync()
        [pending] = db.execute(
            """
            SELECT count(*) FROM ingestion_items i
            JOIN source_versions sv ON sv.id = i.version_id
            WHERE sv.document_id = %s AND i.state = 'pending'
            """,
            (document,),
        ).fetchone()
        assert pending == 1
        with service(worker, args.api_dir):
            region, recovered, _ = wait_for_search(
                eng, EDIT.replace("sapphire", "copper"), monotonic()
            )
            assert recovered["source"]["document_id"] == document
            assert recovered in browser_search(sup)[1]
            check_citation(eng, region, recovered)
            assert version_count(document) == 3
            sync()
            assert recovered in browser_search(eng)[1]
            assert version_count(document) == 3
            _, graph_recovered = check_graph(eng, recovered)

            # Delete while the connector is offline. A fresh inventory must reconcile
            # the missing source on restart, even though no deletion was delivered.
            mutate("delete", NAME)
            assert recovered in browser_search(eng)[1]
            assert recovered in browser_search(sup)[1]
            sync()
            for page, credential in ((eng, engineering), (sup, support)):
                check_absent_search(*browser_search(page))
                check_denied(page, args, credential, root, (recovered, graph_recovered))
            wait_for(lambda: version_count(document) == 0, "source version cleanup")

    print(json.dumps(measurements, sort_keys=True))
    print(
        "R6 live: initial import, edit, grant, revocation, replay, restart and reconciliation passed."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--api-base", required=True)
    parser.add_argument("--api-dir", type=Path, required=True)
    parser.add_argument("--api-python", type=Path, required=True)
    parser.add_argument("--fixture-root", type=Path, required=True)
    args = parser.parse_args()
    args.base = args.base.rstrip("/")
    args.api_base = args.api_base.rstrip("/")
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        run(
            args,
            os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
            os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
            db,
        )


if __name__ == "__main__":
    main()
