"""Verify scoped findings in the read-only change brief."""

import argparse
import os
import shutil
from uuid import uuid4

import psycopg
from p05_workspace import EXAMPLES, connect, import_file, json_file
from p07b_impact import EVIDENCE, check_citation, lookup, submit
from playwright.sync_api import expect, sync_playwright

FINDINGS = "**/api/workspace/issues?*"
TITLE = "Open findings for this change"
MOCK_CONFLICT = json_file(EXAMPLES / "listIssues-response-ok.json")["items"][0]
MOCK_REQUEST = json_file(EXAMPLES / "analyzeImpact-request-ok.json")


def analyze(page, live):
    page.get_by_role("button", name="Impact Studio").click()
    if live:
        entities = lookup(page, "Auth API")
        auth = next(
            entity for entity in entities if entity["name"] == "Production Auth API"
        )
        page.get_by_label("Changed entity").select_option(auth["id"])
    requests = []

    def record(request):
        if "/api/workspace/issues" in request.url:
            requests.append(request.url)

    page.on("request", record)
    try:
        submit(page, MOCK_REQUEST)
        brief = page.get_by_role("region", name=TITLE)
        expect(brief.get_by_role("button", name="Load open findings")).to_be_visible()
        assert not requests, requests
        return brief
    finally:
        page.remove_listener("request", record)


def load(brief, label="Load open findings"):
    button = brief.get_by_role("button", name=label)
    button.focus()
    with brief.page.expect_response(FINDINGS) as response:
        button.press("Enter")
    assert response.value.ok
    assert "status=open" in response.value.url
    expect(brief.get_by_role("status")).to_contain_text("page")
    return response.value.json()


def show_conflict(brief, issue):
    first_value = issue["claims"][0]["value"]
    row = brief.get_by_role("listitem").filter(
        has_text=issue["message"],
        has=brief.page.get_by_role(
            "button", name=f"Open passage for {first_value}", exact=True
        ),
    )
    expect(row.get_by_role("heading", name="Conflicting guidance")).to_be_visible()
    for claim in issue["claims"]:
        button = row.get_by_role("button", name=f"Open passage for {claim['value']}")
        check_citation(brief.page, button, claim["evidence_id"])


def check_mock(page, brief):
    load(brief)
    show_conflict(brief, MOCK_CONFLICT)
    expect(
        brief.get_by_text("The cutover checklist is past its explicit review date.")
    ).to_have_count(0)

    examples = {
        "reviewed": {
            **MOCK_CONFLICT,
            "id": "issue_reviewed",
            "review_status": "accepted",
        },
        "out of scope": {
            **MOCK_CONFLICT,
            "claims": [
                {
                    **claim,
                    "scope": {**claim["scope"], "effective_to": MOCK_REQUEST["as_of"]},
                }
                for claim in MOCK_CONFLICT["claims"]
            ],
        },
        "different environment": {
            **MOCK_CONFLICT,
            "claims": [
                {**claim, "scope": {**claim["scope"], "environment": "sandbox"}}
                for claim in MOCK_CONFLICT["claims"]
            ],
        },
        "unrelated entity": {
            **MOCK_CONFLICT,
            "claims": [
                {**claim, "subject_entity_id": "ent_unrelated"}
                for claim in MOCK_CONFLICT["claims"]
            ],
        },
    }
    excluded = [{**item, "message": label} for label, item in examples.items()]
    freshness = json_file(EXAMPLES / "listIssues-response-freshness.json")["items"][0]
    freshness = {
        **freshness,
        "message": "An impact source is past its review date.",
        "evidence_ids": ["ev_ordering_dependency"],
    }

    def pages(route):
        if "cursor=more" in route.request.url:
            route.fulfill(
                json={"items": [MOCK_CONFLICT, freshness], "next_cursor": None}
            )
        else:
            route.fulfill(json={"items": excluded, "next_cursor": "more"})

    page.route(FINDINGS, pages)
    load(brief, "Refresh findings")
    expect(brief.get_by_role("status")).to_have_text(
        "No matching open findings on page 1."
    )
    expect(brief.get_by_text("Coverage is partial.", exact=False)).to_be_visible()
    expect(brief.get_by_role("listitem")).to_have_count(0)
    load(brief, "Next findings page")
    expect(brief.get_by_text("Coverage is partial.", exact=False)).to_have_count(0)
    expect(brief.get_by_role("button", name="Refresh findings")).to_be_focused()
    show_conflict(brief, MOCK_CONFLICT)
    row = brief.get_by_role("listitem").filter(has_text=freshness["message"])
    expect(row.get_by_role("heading", name="Source freshness")).to_be_visible()
    check_citation(
        page,
        row.get_by_role("button", name="Open finding passage"),
        "ev_ordering_dependency",
    )
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")


def check_live(page, brief):
    engineering = load(brief)
    restricted = next(
        issue
        for issue in engineering["items"]
        if "batch lookup cap" in issue["message"]
    )
    show_conflict(brief, restricted)
    auth = next(
        issue
        for issue in engineering["items"]
        if "legacy token lifetime" in issue["message"]
    )
    show_conflict(brief, auth)

    page.get_by_role("button", name="Disconnect").click()
    expect(brief).to_have_count(0)
    connect(page, os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"])
    brief = analyze(page, live=True)
    support = load(brief)
    expect(brief.get_by_text(restricted["message"])).to_have_count(0)
    assert {restricted["id"], auth["id"]}.isdisjoint(
        issue["id"] for issue in support["items"]
    )
    expect(brief.get_by_text(auth["message"])).to_have_count(0)
    checkout = next(
        issue
        for issue in support["items"]
        if "checkout retry window" in issue["message"]
    )
    show_conflict(brief, checkout)

    claim = checkout["claims"][0]
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        row = conn.execute(
            """
            DELETE FROM document_grants AS g
            USING source_versions AS v, evidence_chunks AS c
            WHERE g.document_id = v.document_id AND v.id = c.version_id
              AND c.id = %s AND g.principal_id = 'support'
            RETURNING g.document_id
            """,
            (claim["evidence_id"].removeprefix("ev_"),),
        ).fetchone()
        assert row is not None
        try:
            with page.expect_response(EVIDENCE + claim["evidence_id"]) as masked:
                brief.get_by_role(
                    "button", name=f"Open passage for {claim['value']}"
                ).click()
            assert masked.value.status == 404
            dialog = page.get_by_role("dialog", name="Source citation")
            expect(dialog.get_by_role("alert")).to_have_text(
                "The requested item is unavailable."
            )
            page.keyboard.press("Escape")
            expect(dialog).to_have_count(0)
            refreshed = load(brief, "Refresh findings")
            assert checkout["id"] not in {issue["id"] for issue in refreshed["items"]}
            expect(brief.get_by_text(checkout["message"])).to_have_count(0)
        finally:
            conn.execute(
                "INSERT INTO document_grants (document_id, principal_id) VALUES (%s, 'support')",
                (row[0],),
            )


def check_replacement(page, base):
    def upload(key, minutes):
        content = (
            "# Synthetic R9 retry guidance\n\n"
            "Production Pilot Checkout depends on Production Auth API for tokens.\n\n"
            f"The production Pilot Checkout checkout retry window is {minutes} minutes.\n\n"
            "Review this pilot checklist by November 19, 2026 at 10:00 UTC.\n"
        )
        job = import_file(
            page,
            {
                "name": "pilot-retry.md",
                "mimeType": "text/markdown",
                "buffer": content.encode(),
            },
            key,
        )
        expect(job.get_by_role("status")).to_contain_text("Import complete")

    page.get_by_role("button", name="Disconnect").click()
    credential = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
    connect(page, credential)
    prefix = f"r9-replacement-{uuid4().hex}"
    upload(f"{prefix}-a", 17)
    upload(f"{prefix}-b", 23)

    brief = analyze(page, live=True)
    before = load(brief)
    conflict = next(
        issue
        for issue in before["items"]
        if issue["kind"] == "conflict"
        and {claim["value"] for claim in issue["claims"]}
        == {"17 minutes", "23 minutes"}
    )
    show_conflict(brief, conflict)
    freshness_rows = brief.get_by_role("listitem").filter(
        has_text="This source is past its explicit review date."
    )
    expect(freshness_rows).to_have_count(2)
    for index in range(2):
        with page.expect_response(EVIDENCE + "*") as response:
            freshness_rows.nth(index).get_by_role(
                "button", name="Open finding passage"
            ).click()
        assert response.value.ok
        assert "Review this pilot checklist" in response.value.json()["quote"]
        page.keyboard.press("Escape")
    retired = next(
        claim for claim in conflict["claims"] if claim["value"] == "17 minutes"
    )

    upload(f"{prefix}-a", 23)
    response = page.request.get(
        f"{base}/api/workspace/evidence/{retired['evidence_id']}",
        headers={"Authorization": f"Bearer {credential}"},
    )
    assert response.status == 404
    brief = analyze(page, live=True)
    after = load(brief)
    assert conflict["id"] not in {issue["id"] for issue in after["items"]}
    expect(
        brief.get_by_role("button", name="Open passage for 17 minutes")
    ).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", required=True)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    live = args.mode == "live"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(args.base, wait_until="networkidle")
            if live:
                connect(page, os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"])
            brief = analyze(page, live)
            if live:
                check_live(page, brief)
                check_replacement(page, args.base)
            else:
                check_mock(page, brief)
            assert not errors, errors
        finally:
            browser.close()
    print(f"R9 {args.mode} cited change brief passed.")


if __name__ == "__main__":
    main()
