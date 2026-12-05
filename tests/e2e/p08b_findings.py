"""Browser acceptance checks for documentation findings and human reviews."""

import argparse
import os
import shutil
from pathlib import Path

from p05_workspace import (
    EXAMPLES,
    P02,
    close_citation,
    connect,
    json_file,
    open_citation,
)
from playwright.sync_api import expect, sync_playwright

ISSUES = "**/api/workspace/issues?*"
EVIDENCE = "**/api/workspace/evidence/"
REVIEWS = "**/api/workspace/issues/*/reviews"


def enter(page, base, credential=None):
    page.goto(base, wait_until="networkidle")
    if credential is not None:
        connect(page, credential)
    with page.expect_response(ISSUES) as response:
        page.get_by_role("button", name="Knowledge Health", exact=True).click()
    assert response.value.ok
    return page.get_by_role("region", name="Documentation findings")


def filter_findings(section, kind="", status=""):
    response = None
    for label, value in (("Finding type", kind), ("Review status", status)):
        control = section.get_by_label(label)
        if control.input_value() != value:
            with section.page.expect_response(ISSUES) as request:
                control.select_option(value)
            assert request.value.ok
            response = request.value
            expect(section.get_by_text("Loading findings…")).to_have_count(0)
    if response is None:
        with section.page.expect_response(ISSUES) as request:
            section.get_by_role("button", name="Refresh findings").click()
        response = request.value
    assert response.ok
    return response.json()


def all_findings(section, kind, status=""):
    data = filter_findings(section, kind, status)
    items = data["items"]
    while data["next_cursor"]:
        with section.page.expect_response(ISSUES) as response:
            section.get_by_role("button", name="Load more findings").click()
        assert response.value.ok
        data = response.value.json()
        items.extend(data["items"])
    expect(section.get_by_role("article")).to_have_count(len(items))
    assert len({item["id"] for item in items}) == len(items)
    return items


def finding(section, issue):
    return section.get_by_role("article", name=issue["message"], exact=True)


def inspect(page, article, evidence_ids):
    with page.expect_response(EVIDENCE + evidence_ids[0]) as response:
        article.locator("summary").focus()
        page.keyboard.press("Enter")
    assert response.value.ok
    expect(article.locator("blockquote")).to_have_count(len(evidence_ids))


def compare(page, article, issue):
    claims = issue["claims"]
    assert len(claims) == 2
    inspect(page, article, [claim["evidence_id"] for claim in claims])
    quotes = set()
    for index, claim in enumerate(claims):
        passage = article.locator(".finding-passage").nth(index)
        expect(passage.get_by_text(claim["value"], exact=True)).to_be_visible()
        expect(
            passage.get_by_text(claim["scope"]["environment"], exact=True)
        ).to_be_visible()
        expected_dates = [
            claim["scope"][key]
            for key in ("effective_from", "effective_to")
            if claim["scope"][key] is not None
        ]
        expect(passage.locator("time")).to_have_count(len(expected_dates))
        for date_index, value in enumerate(expected_dates):
            expect(passage.locator("time").nth(date_index)).to_have_attribute(
                "datetime", value
            )
        button = passage.get_by_role("button", name="Open citation")
        with page.expect_response(EVIDENCE + claim["evidence_id"]) as response:
            dialog = open_citation(page, button)
        evidence = response.value.json()
        assert evidence["id"] == claim["evidence_id"]
        expect(
            dialog.get_by_text(evidence["source"]["version_id"], exact=True)
        ).to_be_visible()
        expect(passage.locator("blockquote")).to_have_text(evidence["quote"])
        expect(dialog.locator("blockquote")).to_have_text(evidence["quote"])
        quotes.add(evidence["quote"])
        close_citation(page, dialog, button)
    return frozenset(quotes)


def submit_review(article, decision, expected_status):
    article.get_by_label("Decision (required)").select_option(decision)
    article.get_by_label("Reason (required)").fill(
        "Verified against the cited synthetic source."
    )
    with article.page.expect_response(REVIEWS) as response:
        article.get_by_role("button", name="Record review").click()
    assert response.value.status == expected_status
    return response.value.json() if response.value.ok else None


def check_mock(page, section, base, screenshot):
    expect(page.get_by_text("Mock workspace", exact=True)).to_be_visible()
    items = all_findings(section, "")
    assert {item["kind"] for item in items} == {"conflict", "freshness", "edge_review", "ownership_gap"}
    conflict = json_file(EXAMPLES / "listIssues-response-ok.json")["items"][0]
    [visible] = all_findings(section, "conflict")
    assert visible == conflict
    article = finding(section, conflict)
    quotes = compare(page, article, conflict)
    assert quotes == {
        json_file(EXAMPLES / f"getEvidence-response-conflict-{side}.json")["quote"]
        for side in ("a", "b")
    }

    page.set_viewport_size({"width": 320, "height": 844})
    assert page.locator("body").evaluate(
        "(body) => body.scrollWidth === window.innerWidth"
    )
    if screenshot:
        page.screenshot(path=str(screenshot), full_page=True)
    article.locator("summary").click()
    expect(article.locator("blockquote")).to_have_count(0)
    page.route(
        EVIDENCE + conflict["claims"][1]["evidence_id"],
        lambda route: route.fulfill(
            status=404, json={"message": "Private source title"}
        ),
        times=1,
    )
    article.locator("summary").click()
    expect(article.get_by_text("Cited passage 2 is unavailable.")).to_be_visible()
    expect(article.get_by_text("Private source title")).to_have_count(0)
    expect(article.get_by_role("button", name="Record review")).to_have_count(0)
    filter_findings(section, "conflict")
    article = finding(section, conflict)
    article.locator("summary").click()
    expect(article.get_by_role("button", name="Record review")).to_be_visible()
    page.route(
        REVIEWS,
        lambda route: route.fulfill(
            status=404, json={"message": "Private finding title"}
        ),
        times=1,
    )
    submit_review(article, "accept", 404)
    expect(article.get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )
    expect(article.get_by_text("Private finding title")).to_have_count(0)

    filter_findings(section, "conflict")
    article = finding(section, conflict)
    article.locator("summary").click()
    review = submit_review(article, "accept", 201)
    assert review["decision"] == "accept" and review["issue_id"] == conflict["id"]
    expect(section.get_by_role("status").first).to_have_text(
        "Review recorded. Finding accepted."
    )
    expect(section.get_by_role("status").first).to_be_focused()
    section.get_by_role("button", name="Refresh findings").click()
    expect(
        finding(section, conflict).get_by_text("Accepted", exact=True)
    ).to_be_visible()
    section = enter(page, base)
    [updated] = all_findings(section, "conflict", "accepted")
    assert updated["id"] == conflict["id"]
    assert not all_findings(section, "conflict", "open")
    expect(section.get_by_text("No findings match these filters.")).to_be_visible()

    [freshness] = all_findings(section, "freshness")
    article = finding(section, freshness)
    inspect(page, article, freshness["evidence_ids"])
    expect(article.get_by_text("Review due", exact=True).first).to_be_visible()
    expect(article.locator("time")).to_have_attribute(
        "datetime", freshness["review_due_at"]
    )
    [edge] = all_findings(section, "edge_review")
    inspect(page, finding(section, edge), edge["edge"]["evidence_ids"])
    print(
        "P08b mock passed: filters, pagination, exact citations, mobile, missing evidence, safe 404, and review after reload."
    )


def check_live(page, section, base, engineering, support):
    conflicts = all_findings(section, "conflict", "open")
    pairs = {
        compare(page, finding(section, issue), issue): issue for issue in conflicts
    }
    manifest = json_file(P02 / "manifest.json")

    def quote_pair(labels):
        return frozenset(
            manifest["evidence"][manifest["claims"][label]["evidence_id"]]["quote"]
            for label in labels
        )

    cases = json_file(P02 / "gold" / "development.json")["cases"]
    checked = {True: 0, False: 0}
    for case in cases:
        if case["operation_id"] != "listIssues" or "claim_pair" not in case.get(
            "context", {}
        ):
            continue
        expected = case["expected"]["conflict"]
        assert (quote_pair(case["context"]["claim_pair"]) in pairs) is expected, case[
            "id"
        ]
        checked[expected] += 1
    assert checked == {True: 3, False: 3}

    freshness = all_findings(section, "freshness", "open")
    for rule in ("review_due", "superseded"):
        issue = next(item for item in freshness if item["rule"] == rule)
        article = finding(section, issue)
        inspect(page, article, issue["evidence_ids"])
        if rule == "review_due":
            expect(article.locator("time")).to_have_attribute(
                "datetime", issue["review_due_at"]
            )
        else:
            expect(article.get_by_text("Superseded", exact=True)).to_be_visible()

    section = enter(page, base, support)
    visible = all_findings(section, "conflict", "open")
    support_pairs = {
        compare(page, finding(section, issue), issue): issue for issue in visible
    }
    permission_case = next(case for case in cases if case["id"] == "P02-P04")
    assert all(
        quote_pair(labels) not in support_pairs
        for labels in permission_case["expected"]["forbidden_claim_pairs"]
    )
    hidden_quotes = {
        manifest["evidence"][evidence_id]["quote"]
        for evidence_id in permission_case["expected"]["forbidden_evidence_ids"]
    }
    assert hidden_quotes.isdisjoint(set().union(*support_pairs))
    retry_pair = quote_pair(("checkout_retry_a", "checkout_retry_b"))
    issue = support_pairs[retry_pair]
    article = finding(section, issue)
    submit_review(article, "accept", 403)
    expect(article.get_by_role("alert")).to_have_text(
        "This action is unavailable to your session."
    )

    section = enter(page, base, engineering)
    all_findings(section, "conflict", "open")
    article = finding(section, issue)
    compare(page, article, issue)
    submit_review(article, "accept", 201)
    expect(section.get_by_role("status").first).to_have_text(
        "Review recorded. Finding accepted."
    )
    section = enter(page, base, engineering)
    assert issue["id"] in {
        item["id"] for item in all_findings(section, "conflict", "accepted")
    }
    remaining = all_findings(section, "conflict", "open")
    assert issue["id"] not in {item["id"] for item in remaining}
    stale = remaining[0]
    article = finding(section, stale)
    compare(page, article, stale)
    winner = page.request.post(
        f"{base}/api/workspace/issues/{stale['id']}/reviews",
        headers={"Authorization": f"Bearer {engineering}"},
        data={"decision": "reject", "reason": "Recorded in a second session."},
    )
    assert winner.status == 201
    submit_review(article, "accept", 409)
    expect(article.get_by_role("alert")).to_have_text(
        "The item changed. Refresh and try again."
    )
    assert stale["id"] in {
        item["id"] for item in all_findings(section, "conflict", "rejected")
    }
    print(
        f"P08b live passed: 3/3 development conflicts, 0/3 decoys flagged, {len(conflicts) * 2} exact conflict citations, 2 freshness rules, scoped Support, persisted reviews and safe 409."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", default="http://127.0.0.1:3108")
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            page = browser.new_page(viewport={"width": 1360, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            if args.mode == "mock":
                check_mock(page, enter(page, args.base), args.base, args.screenshot)
            else:
                engineering = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
                support = os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"]
                check_live(
                    page,
                    enter(page, args.base, engineering),
                    args.base,
                    engineering,
                    support,
                )
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
