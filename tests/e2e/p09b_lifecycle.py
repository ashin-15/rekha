"""Exercise source lifecycle in a disposable, P02-seeded live workspace."""

import argparse
import json
import os
import shutil
from hashlib import sha256
from uuid import uuid4

import psycopg
from p05_workspace import (
    close_citation,
    connect,
    import_file,
    open_citation,
    question,
    search,
)
from p07b_impact import lookup, submit
from p08b_findings import all_findings
from playwright.sync_api import expect, sync_playwright

TITLE = "Synthetic Lifecycle Beacon"
ROOT = "Production Lifecycle Relay"
QUERY = "Lifecycle Beacon"
QUESTION = "What is the Production Lifecycle Beacon refresh interval?"
PREFIX = "/api/workspace/"


def source(minutes):
    return (
        f"# {TITLE}\n\n"
        f"Production Lifecycle Beacon depends on {ROOT} for tokens.\n\n"
        f"The production Lifecycle Beacon refresh interval is {minutes} minutes.\n\n"
        "Review this Lifecycle Beacon by November 1, 2026 at 10:00 UTC.\n"
    ).encode()


def load_file(page, key, minutes):
    job = import_file(
        page,
        {
            "name": "lifecycle-beacon.md",
            "mimeType": "text/markdown",
            "buffer": source(minutes),
        },
        key,
    )
    expect(job.get_by_role("status")).to_contain_text("Import complete")


def search_source(page, title, minutes=None):
    with page.expect_response(f"**{PREFIX}search") as response:
        region = search(page, QUERY)
    hits = response.value.json()["hits"]
    matches = [
        hit["evidence"] for hit in hits if hit["evidence"]["source"]["title"] == title
    ]
    expect(
        region.get_by_text(
            f"{len(hits)} {'match' if len(hits) == 1 else 'matches'}", exact=True
        )
    ).to_be_visible()
    if minutes is None:
        assert not matches
        expect(region.get_by_role("heading", name=title, exact=True)).to_have_count(0)
        expect(
            region.get_by_role("button", name=f"Open citation from {title}")
        ).to_have_count(0)
        return
    hit = next(item for item in matches if f"{minutes} minutes" in item["quote"])
    button = region.locator(".hit").filter(has_text=hit["quote"]).get_by_role("button")
    expect(button).to_be_visible()
    return hit, button


def answer_source(page, minutes=None):
    with page.expect_response(f"**{PREFIX}questions") as response:
        region = question(page, QUESTION)
    answer = response.value.json()
    if minutes is None:
        assert answer["status"] == "abstained", answer
        expect(
            region.get_by_role("button", name="Open citation", exact=False)
        ).to_have_count(0)
    else:
        assert answer["status"] == "answered", answer
        expect(
            region.get_by_text(f"{minutes} minutes", exact=False).first
        ).to_be_visible()
    return answer


def check_impact(page, visible):
    page.get_by_role("button", name="Impact Studio").click()
    entities = lookup(page, ROOT)
    if not visible:
        assert entities == [], entities
        expect(page.get_by_text("No matching entities.")).to_be_visible()
        return
    root = next(entity for entity in entities if entity["name"] == ROOT)
    page.get_by_label("Changed entity").select_option(root["id"])
    result = submit(
        page,
        {
            "change": "Rotate relay tokens",
            "environment": "production",
            "as_of": "2026-11-20T12:00:00Z",
            "max_depth": 3,
        },
    )
    assert result["paths"], result
    expect(
        page.get_by_role("heading", name="Direct path to Production Lifecycle Beacon")
    ).to_be_visible()
    return root["id"]


def check_findings(page, markers, document=None):
    with page.expect_response(f"**{PREFIX}issues?*"):
        page.get_by_role("button", name="Knowledge Health", exact=True).click()
    section = page.get_by_role("region", name="Documentation findings")
    items = all_findings(section, "freshness")
    if document:
        (issue,) = [
            item for item in items if item["review_due_at"] == "2026-11-01T10:00:00Z"
        ]
        article = section.get_by_role("article").nth(items.index(issue))
        evidence_id = issue["evidence_ids"][0]
        with page.expect_response(f"**{PREFIX}evidence/{evidence_id}") as response:
            article.locator("summary").press("Enter")
        assert response.value.json()["source"]["document_id"] == document
        expect(
            article.get_by_role("button", name="Open citation", exact=False)
        ).to_be_visible()
        assert all(marker not in json.dumps(items) for marker in markers)
        return issue
    assert all(marker not in json.dumps(items) for marker in markers)
    expect(section.get_by_text(TITLE, exact=True)).to_have_count(0)


def check_safe_404(page, base, credential, path, missing, method="GET"):
    headers = {"Authorization": f"Bearer {credential}"}
    responses = [
        page.request.fetch(f"{base}{PREFIX}{value}", method=method, headers=headers)
        for value in (path, missing)
    ]
    assert [response.status for response in responses] == [404, 404]
    bodies = [response.json() for response in responses]
    for body in bodies:
        body.pop("request_id", None)
    assert bodies[0] == bodies[1], bodies


def switch(page, credential):
    page.get_by_role("button", name="Disconnect").click()
    expect(page.get_by_label("API session credential")).to_be_focused()
    connect(page, credential)
    expect(page.get_by_label("Search terms")).to_have_value("")
    expect(page.get_by_role("region", name="Source cleanup")).to_have_count(0)
    expect(page.get_by_role("region", name="Latest import")).to_have_count(0)


def run(page, base, engineering, support, db):
    page.goto(base, wait_until="networkidle")
    connect(page, engineering)
    key = f"p09b-{uuid4().hex}"
    load_file(page, key, 17)
    before, button = search_source(page, key, 17)
    dialog = open_citation(page, button)
    expect(dialog.locator("blockquote")).to_have_text(before["quote"])
    close_citation(page, dialog, button)
    assert before["source"]["version_id"] in json.dumps(answer_source(page, 17))
    root = check_impact(page, True)
    document = before["source"]["document_id"]
    issue = check_findings(page, [], document)

    pending = []
    page.route(f"**{PREFIX}search", lambda route: pending.append(route), times=1)
    region = search(page, QUERY)
    expect(region.get_by_text("Searching sources…")).to_be_visible()
    switch(page, support)
    assert len(pending) == 1
    pending[0].continue_()
    expect(page.get_by_text(key, exact=True)).to_have_count(0)
    search_source(page, key)
    answer_source(page)
    check_impact(page, False)
    check_findings(page, [issue["id"], before["id"], TITLE])
    check_safe_404(
        page, base, support, f"documents/{document}", f"documents/{uuid4()}", "DELETE"
    )
    check_safe_404(
        page, base, support, f"evidence/{before['id']}", f"evidence/ev_{uuid4().hex}"
    )

    switch(page, engineering)
    _, button = search_source(page, key, 17)
    expect(button).to_be_visible()
    load_file(page, key, 23)
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    expect(page.get_by_label("Search terms")).to_have_value("")
    expect(page.get_by_text(key, exact=True)).to_have_count(0)
    active, button = search_source(page, key, 23)
    assert active["source"]["document_id"] == document
    assert active["source"]["version_id"] != before["source"]["version_id"]
    answer = answer_source(page, 23)
    assert active["source"]["version_id"] in json.dumps(answer)
    assert before["source"]["version_id"] not in json.dumps(answer)
    check_safe_404(
        page,
        base,
        engineering,
        f"evidence/{before['id']}",
        f"evidence/ev_{uuid4().hex}",
    )
    active_issue = check_findings(page, [issue["id"]], document)
    _, button = search_source(page, key, 23)
    dialog = open_citation(page, button)
    remove = dialog.get_by_role("button", name="Delete this source")
    remove.focus()
    page.keyboard.press("Enter")
    confirmation = page.get_by_role("dialog", name="Delete source?")
    keep = confirmation.get_by_role("button", name="Keep source")
    expect(keep).to_be_focused()
    page.keyboard.press("Enter")
    expect(remove).to_be_focused()
    page.keyboard.press("Enter")
    confirm = confirmation.get_by_role("button", name="Delete source", exact=True)
    page.route(f"**{PREFIX}documents/{document}", lambda route: route.abort(), times=1)
    confirm.click()
    expect(confirmation.get_by_role("alert")).to_contain_text("Check your connection")
    expect(confirm).to_be_enabled()

    # Hold only the worker's blob lock so tombstoning and pre-cleanup reads can finish.
    with psycopg.connect(db) as lock:
        for minutes in (17, 23):
            lock.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (sha256(source(minutes)).hexdigest(),),
            )
        held = []
        page.route(
            f"**{PREFIX}documents/{document}", lambda route: held.append(route), times=1
        )
        confirm.click()
        expect(confirmation.get_by_role("status")).to_have_text("Deleting source…")
        assert len(held) == 1
        page.route(f"**{PREFIX}jobs/*", lambda route: route.abort(), times=1)
        with page.expect_response(f"**{PREFIX}documents/{document}") as response:
            held[0].continue_()
        assert response.value.status == 202
        job_id = response.value.json()["job_id"]
        cleanup = page.get_by_role("region", name="Source cleanup")
        expect(cleanup.get_by_role("alert")).to_contain_text("Check your connection")
        expect(cleanup.get_by_role("status")).to_be_focused()
        expect(confirmation).to_have_count(0)
        expect(page.get_by_label("Search terms")).to_have_value("")
        expect(page.get_by_text(key, exact=True)).to_have_count(0)
        with page.expect_response(f"**{PREFIX}jobs/{job_id}") as poll:
            cleanup.get_by_role("button", name="Retry status").click()
        job = poll.value.json()
        assert job["kind"] == "deletion" and job["status"] in {"queued", "running"}, job
        markers = [
            before["id"],
            active["id"],
            document,
            key,
            TITLE,
            issue["id"],
            active_issue["id"],
        ]
        assert all(marker not in json.dumps(job) for marker in markers)
        expect(cleanup.get_by_role("status")).to_have_text(
            "Cleanup queued" if job["status"] == "queued" else "Cleaning up source"
        )
        search_source(page, key)
        answer_source(page)
        check_impact(page, False)
        check_findings(page, markers)
        check_safe_404(
            page,
            base,
            engineering,
            f"evidence/{active['id']}",
            f"evidence/ev_{uuid4().hex}",
        )
        check_safe_404(
            page,
            base,
            engineering,
            f"documents/{document}",
            f"documents/{uuid4()}",
            "DELETE",
        )
        check_safe_404(page, base, support, f"jobs/{job_id}", f"jobs/{uuid4()}")
        impact = page.request.post(
            f"{base}{PREFIX}impact-analyses",
            headers={"Authorization": f"Bearer {engineering}"},
            data={
                "root_entity_id": root,
                "change": "Rotate relay tokens",
                "environment": "production",
                "as_of": "2026-11-20T12:00:00Z",
            },
        )
        assert impact.status == 404, impact.text()

    expect(cleanup.get_by_role("status")).to_have_text("Cleanup complete")
    finished = page.request.get(
        f"{base}{PREFIX}jobs/{job_id}",
        headers={"Authorization": f"Bearer {engineering}"},
    ).json()
    assert finished["status"] == "succeeded" and all(
        marker not in json.dumps(finished) for marker in markers
    )
    search_source(page, key)
    answer_source(page)
    check_impact(page, False)
    check_findings(page, markers)
    switch(page, support)
    check_safe_404(page, base, support, f"jobs/{job_id}", f"jobs/{uuid4()}")
    print(
        "P09b: 4 scoped result surfaces, 2 source versions, and 1 scoped cleanup job verified."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(
                browser.new_page(viewport={"width": 480, "height": 900}),
                args.base.rstrip("/"),
                os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
                os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
                os.environ["DATABASE_URL"],
            )
        finally:
            browser.close()


if __name__ == "__main__":
    main()
