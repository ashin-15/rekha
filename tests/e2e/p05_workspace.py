"""Browser checks for the P05 mock workspace and the live G1 journey."""

import argparse
import json
import os
import shutil
from pathlib import Path
from urllib.parse import quote, urljoin
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "packages" / "contracts" / "examples" / "0.1.0"
ORDERING = ROOT / "fixtures" / "p02a" / "02-ordering.md"
EXPORT = ROOT / "fixtures" / "p02" / "sources" / "team-export.json"
P02 = ROOT / "fixtures" / "p02"
ABSTENTION_TITLES = {
    "insufficient_evidence": "Insufficient evidence",
    "conflicting_evidence": "Sources disagree",
    "scope_required": "More context needed",
}
ORIGIN_LABELS = {
    "markdown_upload": "Markdown upload",
    "text_upload": "Plain text upload",
    "ticket_import": "Ticket export",
    "message_import": "Message export",
    "catalog_import": "Backstage catalog",
}


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def select_file(page, file):
    if not page.get_by_role("dialog", name="Import a source", exact=True).is_visible():
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        page.get_by_role("button", name="Import Source", exact=True).click()
    page.get_by_label("Source file").set_input_files(file)


def import_file(page, path, key=None):
    select_file(page, path)
    if key is not None:
        page.get_by_label("Source key").fill(key)
    page.get_by_role("button", name="Import source", exact=True).click()
    return page.get_by_role("region", name="Latest import")


def drop_files(page, *paths):
    dialog = page.get_by_role("dialog", name="Import a source", exact=True)
    if not dialog.is_visible():
        page.get_by_role("button", name="Import Source", exact=True).click()
    dropzone = dialog.locator(".intake-form")
    dropzone.scroll_into_view_if_needed()
    bounds = dropzone.bounding_box()
    assert bounds is not None
    session = page.context.new_cdp_session(page)
    try:
        for event in ("dragEnter", "dragOver", "drop"):
            session.send(
                "Input.dispatchDragEvent",
                {
                    "type": event,
                    "x": bounds["x"] + bounds["width"] / 2,
                    "y": bounds["y"] + bounds["height"] / 2,
                    "data": {
                        "items": [],
                        "files": [str(path) for path in paths],
                        "dragOperationsMask": 1,
                    },
                },
            )
    finally:
        session.detach()


def question(page, text):
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Ask a question", exact=True).click()
    page.get_by_label("Your question").fill(text)
    page.get_by_role("button", name="Get answer").click()
    return page.get_by_role("region", name="Answer", exact=True)


def search(page, text):
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Search", exact=True).click()
    page.get_by_label("Search terms").fill(text)
    page.get_by_role("button", name="Search sources", exact=True).click()
    return page.get_by_role("region", name="Search results")


def open_citation(page, button):
    button.focus()
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog", name="Source citation")
    expect(dialog).to_be_visible()
    expect(dialog.get_by_text("Source version", exact=True)).to_be_visible()
    expect(dialog.get_by_text("Character range", exact=True)).to_be_visible()
    expect(dialog.locator("blockquote")).not_to_be_empty()
    return dialog


def close_citation(page, dialog, button):
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(button).to_be_focused()


def search_from_abstention(page, answer, submitted, edited=None):
    queries = []

    def record_search(request):
        if request.url.endswith("/api/workspace/search"):
            queries.append(request.post_data_json["query"])

    page.on("request", record_search)
    try:
        action = answer.get_by_role("button", name="Search source passages", exact=True)
        action.press("Space")
        expect(page.get_by_role("tab", name="Search", exact=True)).to_have_attribute(
            "aria-selected", "true"
        )
        field = page.get_by_label("Search terms")
        expect(field).to_be_focused()
        expect(field).to_have_value(submitted)
        expect(page.get_by_label("Source origin")).to_have_value("")
        results = page.get_by_role("region", name="Search results")
        expect(results.get_by_role("status")).to_have_text(
            "Enter a term to find matching passages."
        )
        if edited is not None:
            field.fill(edited)
        assert not queries, "Opening the Search tab submitted a search."
        with page.expect_response(
            lambda response: response.url.endswith("/api/workspace/search")
        ) as observed:
            page.keyboard.press("Enter")
        assert observed.value.ok
        assert queries == [edited if edited is not None else submitted]
        hits = observed.value.json()["hits"]
        expect(results.get_by_role("listitem")).to_have_count(len(hits))
        for row, hit in zip(results.get_by_role("listitem").all(), hits, strict=True):
            source = hit["evidence"]["source"]
            expect(row.get_by_role("heading")).to_have_text(source["title"])
            expect(
                row.get_by_text(ORIGIN_LABELS[source["origin"]], exact=True)
            ).to_be_visible()
        if not hits:
            expect(
                results.get_by_text("No matching sources.", exact=False)
            ).to_be_visible()
        return results, hits
    finally:
        page.remove_listener("request", record_search)


def check_search_hit(page, results, hits, index):
    evidence = hits[index]["evidence"]
    button = (
        results.get_by_role("listitem")
        .nth(index)
        .get_by_role("button", name="Open citation", exact=False)
    )
    with page.expect_request(
        lambda request: "/api/workspace/evidence/" in request.url
    ) as observed:
        dialog = open_citation(page, button)
    assert observed.value.url.endswith("/" + quote(evidence["id"], safe=""))
    expect(
        dialog.get_by_text(evidence["source"]["version_id"], exact=True)
    ).to_be_visible()
    expect(dialog.locator("blockquote")).to_have_text(evidence["quote"])
    close_citation(page, dialog, button)


def submit_origin_search(page, query, origin="", *, keyboard=False):
    field = page.get_by_label("Search terms")
    selector = page.get_by_label("Source origin")
    field.fill(query)
    button = page.get_by_role("button", name="Search sources", exact=True)
    submitted = []

    def record_search(request):
        if request.url.endswith("/api/workspace/search"):
            submitted.append(request.post_data_json)

    page.on("request", record_search)
    try:
        if keyboard:
            field.press("Tab")
            expect(selector).to_be_focused()
            selector.press("ArrowDown")
            expect(selector).to_have_value(origin)
            selector.press("Tab")
            expect(button).to_be_focused()
        else:
            selector.select_option(origin)
        assert not submitted, "Changing origin must wait for explicit submission."
        with page.expect_response(
            lambda response: response.url.endswith("/api/workspace/search")
        ) as observed:
            if keyboard:
                page.keyboard.press("Enter")
            else:
                button.click()
        assert observed.value.ok
        body = {"query": query, "limit": 10}
        if origin:
            body["origin"] = origin
        assert observed.value.request.post_data_json == body
        assert submitted == [body]
    finally:
        page.remove_listener("request", record_search)

    payload = observed.value.json()
    hits = payload["hits"]
    results = page.get_by_role("region", name="Search results")
    expect(results.get_by_role("status")).to_contain_text("is ready.")
    expect(results.get_by_role("listitem")).to_have_count(len(hits))
    for row, hit in zip(results.get_by_role("listitem").all(), hits, strict=True):
        source = hit["evidence"]["source"]
        assert not origin or source["origin"] == origin
        expect(row.get_by_role("heading")).to_have_text(source["title"])
        expect(
            row.get_by_text(ORIGIN_LABELS[source["origin"]], exact=True)
        ).to_be_visible()
    if not hits:
        assert payload == json_file(EXAMPLES / "searchSources-response-empty.json")
        expect(results.get_by_text("No matching sources.", exact=False)).to_be_visible()
        expect(
            results.get_by_role("button", name="Open citation", exact=False)
        ).to_have_count(0)
    return results, hits


def check_mock_origin_search(page, screenshot):
    selector = page.get_by_label("Source origin")
    expect(selector).to_have_value("")
    assert selector.locator("option").all_text_contents() == [
        "All origins",
        *ORIGIN_LABELS.values(),
    ]
    query = json_file(EXAMPLES / "searchSources-request-ok.json")["query"]
    results, hits = submit_origin_search(page, query, "markdown_upload", keyboard=True)
    assert hits
    check_search_hit(page, results, hits, 0)
    if screenshot:
        page.screenshot(path=str(screenshot.with_name(screenshot.stem + "-origin.png")))

    for origin in ("text_upload", "ticket_import", "message_import", "catalog_import"):
        _, empty = submit_origin_search(page, query, origin)
        assert not empty
    _, cleared = submit_origin_search(page, query)
    assert cleared == hits, (
        "Clearing the origin should restore the unfiltered mock results."
    )

    for value in (None, "", [], ["markdown_upload"], "unknown_origin"):
        response = page.request.post(
            urljoin(page.url, "/api/workspace/search"),
            data={"query": query, "origin": value},
        )
        assert response.status == 422 and response.json()["code"] == "unprocessable"

    page.get_by_role("tab", name="Ask a question", exact=True).click()
    expect(selector).to_have_count(0)
    print(
        "R3 mock browser passed: keyboard filtering, exact citation, empty results, clearing, and invalid input."
    )


def check_mock_passage_search(page):
    abstained = json_file(EXAMPLES / "answerQuestion-response-abstained.json")
    submitted = json_file(EXAMPLES / "answerQuestion-request-unsupported.json")[
        "question"
    ]
    pending = []
    for reason, title in ABSTENTION_TITLES.items():
        page.route(
            "**/api/workspace/questions", lambda route: pending.append(route), times=1
        )
        answer = question(page, f"  {submitted}  ")
        expect(answer.get_by_role("status")).to_contain_text(
            "Finding supporting evidence"
        )
        assert pending, "The intercepted question request did not arrive."
        request = pending.pop()
        assert request.request.post_data_json == {"question": submitted}
        page.get_by_label("Your question").fill("Edited while the answer was pending")
        if reason == "insufficient_evidence":
            request.continue_()
        else:
            request.fulfill(json={**abstained, "reason": reason})
        expect(answer.get_by_role("heading", name=title, exact=True)).to_be_visible()
        edited = (
            json_file(EXAMPLES / "searchSources-request-ok.json")["query"]
            if reason == "conflicting_evidence"
            else "unrepresented-kangaroo"
        )
        results, hits = search_from_abstention(page, answer, submitted, edited)
        if reason == "conflicting_evidence":
            assert hits
            check_search_hit(page, results, hits, 0)
        else:
            assert not hits


def check_highlighting(page):
    example = json_file(EXAMPLES / "searchSources-response-ok.json")["hits"][0]
    quotes = ["Order checkout, ORDER checkout and ordering. <script>",
              "Checkout then order. C++ C++", "A related passage without matches."]
    hits = [
        {**example, "rank": index + 1, "evidence": {
            **example["evidence"], "id": f"highlight-{index}", "quote": text
        }} for index, text in enumerate(quotes)
    ]
    requests = []

    def respond(route):
        requests.append(route.request.post_data_json["query"])
        route.fulfill(json={"hits": hits})

    page.route("**/api/workspace/search", respond)
    try:
        results = search(page, "order checkout")
        rows = results.get_by_role("listitem")
        expect(rows).to_have_count(3)
        expect(page.get_by_label("Each word")).to_be_checked()
        expect(rows.nth(0).locator("mark")).to_have_count(5)
        expect(rows.nth(1).locator("mark")).to_have_count(2)
        expect(rows.nth(2).locator("mark")).to_have_count(0)
        expect(rows.nth(0).locator(".passage")).to_have_text(quotes[0])
        expect(rows.nth(0).locator("script")).to_have_count(0)
        page.get_by_label("Search terms").fill("edited")
        expect(rows.nth(0).locator("mark")).to_have_count(5)
        exact = page.get_by_label("Exact phrase")
        page.get_by_label("Each word").focus()
        page.keyboard.press("ArrowRight")
        expect(exact).to_be_checked()
        expect(rows.nth(0).locator("mark")).to_have_count(2)
        expect(rows.nth(1).locator("mark")).to_have_count(0)
        assert requests == ["order checkout"]
        theme = page.get_by_role("switch", name="Dark mode")
        for _ in range(2):
            mark = rows.nth(0).locator("mark").first
            expect(mark).to_have_css("color", "rgb(36, 27, 0)")
            expect(mark).to_have_css("background-color", "rgb(255, 228, 122)")
            theme.click()
        page.get_by_label("Each word").check()
        search(page, "C++")
        expect(rows.nth(1).locator("mark")).to_have_count(2)
        assert requests == ["order checkout", "C++"]
    finally:
        page.unroute("**/api/workspace/search", respond)


def check_mock(page, screenshot):
    expect(page.get_by_text("Mock workspace", exact=True)).to_be_visible()
    expect(
        page.get_by_text("Synthetic mock results from OpenAPI 0.1.0", exact=False)
    ).to_be_visible()
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("button", name="Search sources", exact=True).click()
    expect(page.get_by_role("main").get_by_role("alert")).to_contain_text(
        "Enter a search term"
    )

    upload_panel = page.get_by_role("dialog", name="Import a source")
    select_file(
        page,
        {"name": "unsupported.pdf", "mimeType": "application/pdf", "buffer": b"%PDF"},
    )
    page.get_by_role("button", name="Import source", exact=True).click()
    expect(upload_panel.get_by_role("alert")).to_contain_text("Choose Markdown")
    select_file(
        page,
        {
            "name": "too-large.txt",
            "mimeType": "text/plain",
            "buffer": b"x" * (2 * 1024 * 1024 + 1),
        },
    )
    page.get_by_role("button", name="Import source", exact=True).click()
    expect(upload_panel.get_by_role("alert")).to_contain_text("exceeds the 2 MiB limit")

    drop_files(page, ORDERING)
    expect(page.get_by_label("Source file")).to_have_value(
        r"C:\fakepath\02-ordering.md"
    )
    source_key = page.get_by_label("Source key")
    expect(source_key).to_have_value("02-ordering")
    expect(page.get_by_role("region", name="Latest import")).to_have_count(0)
    source_key.fill("ordering")
    page.get_by_role("button", name="Import source", exact=True).click()
    latest = page.get_by_role("region", name="Latest import")
    expect(latest.get_by_role("status")).to_contain_text("Indexing sources")
    expect(latest.get_by_role("status")).to_contain_text("Import complete")
    expect(latest.get_by_role("status")).to_contain_text("1 of 1 sources ready")

    drop_files(page, ORDERING, EXPORT)
    expect(page.get_by_label("Source key for 02-ordering.md")).to_have_value(
        "02-ordering"
    )
    expect(page.get_by_role("region", name="Import 02-ordering.md")).to_have_count(0)
    page.get_by_role("button", name="Import sources", exact=True).click()
    for filename, ready in ((ORDERING.name, 1), (EXPORT.name, 6)):
        row = page.get_by_role("region", name=f"Import {filename}")
        status = row.get_by_role("status")
        expect(status).to_contain_text("Import complete")
        expect(status).to_contain_text(f"{ready} of {ready} sources ready")

    page.get_by_role("button", name="Import Source", exact=True).click()
    page.get_by_label("Source file").set_input_files(
        [
            {"name": "same.md", "mimeType": "text/markdown", "buffer": b"# First"},
            {"name": "same.txt", "mimeType": "text/plain", "buffer": b"Second"},
            {"name": "broken.json", "mimeType": "application/json", "buffer": b"{"},
            {"name": "valid.md", "mimeType": "text/markdown", "buffer": b"# Valid"},
        ]
    )
    page.get_by_role("button", name="Import sources", exact=True).click()
    for filename in ("same.md", "same.txt"):
        row = page.get_by_role("region", name=f"Import {filename}")
        expect(row.get_by_role("alert")).to_have_text(
            "Use a unique source key in this batch."
        )
    rejected = page.get_by_role("region", name="Import broken.json")
    expect(rejected.get_by_role("alert")).to_contain_text(
        "Check the file or request fields"
    )
    valid = page.get_by_role("region", name="Import valid.md")
    expect(valid.get_by_role("status")).to_contain_text("Import complete")

    latest = import_file(page, EXPORT)
    expect(latest.get_by_role("status")).to_contain_text("6 of 6 sources ready")

    export_example = json_file(EXAMPLES / "createIngestion-request-export.json")
    latest = import_file(
        page,
        {
            "name": "duplicate-export.json",
            "mimeType": "application/json",
            "buffer": export_example["file"].encode("utf-8"),
        },
    )
    expect(
        latest.get_by_text("Source 2: Duplicate source key", exact=True)
    ).to_be_visible()
    expect(latest.get_by_role("status")).to_contain_text(
        "Import finished with rejections"
    )
    expect(latest.get_by_role("status")).to_contain_text("1 of 2 sources ready")

    # A connection failure recovers without resubmitting the source.
    page.route("**/api/workspace/jobs/**", lambda route: route.abort(), times=1)
    latest = import_file(
        page,
        {
            "name": "indexing-failure.md",
            "mimeType": "text/markdown",
            "buffer": b"# Synthetic indexing failure",
        },
    )
    expect(
        page.get_by_role("region", name="Indexing status").get_by_text("Reconnecting to check import status.", exact=False)
    ).to_be_visible()
    expect(latest.get_by_role("button", name="Retry status")).to_have_count(0)
    expect(latest.get_by_role("status")).to_contain_text(
        "Import failed", timeout=10_000
    )
    expect(latest.get_by_text("Source 1: Indexing failed", exact=True)).to_be_visible()

    results = search(page, "unrepresented-kangaroo")
    expect(results.get_by_text("No matching sources.", exact=False)).to_be_visible()
    pending = []
    page.route("**/api/workspace/search", lambda route: pending.append(route), times=1)
    results = search(
        page, json_file(EXAMPLES / "searchSources-request-ok.json")["query"]
    )
    expect(results.get_by_text("Searching sources…", exact=True)).to_be_visible()
    assert pending, "The intercepted search request did not arrive."
    pending[0].continue_()

    passage = json_file(EXAMPLES / "getEvidence-response-ordering.json")
    expect(
        results.get_by_role("heading", name=passage["source"]["title"])
    ).to_be_visible()
    button = results.get_by_role("button", name="Open citation", exact=False)
    dialog = open_citation(page, button)
    expect(
        dialog.get_by_text(passage["source"]["version_id"], exact=True)
    ).to_be_visible()
    expect(dialog.locator("blockquote")).to_have_text(passage["quote"])
    if screenshot:
        page.screenshot(path=str(screenshot), full_page=True)
    close_citation(page, dialog, button)

    # Citation resolution must reject a response for a different source version.
    wrong_version = {
        **passage,
        "source": {**passage["source"], "version_id": "other_version"},
    }
    page.route(
        "**/api/workspace/evidence/**",
        lambda route: route.fulfill(json=wrong_version),
        times=1,
    )
    button.click()
    dialog = page.get_by_role("dialog", name="Source citation")
    expect(dialog.get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )
    expect(dialog.get_by_text("other_version")).to_have_count(0)
    close_citation(page, dialog, button)

    page.route(
        "**/api/workspace/evidence/**",
        lambda route: route.fulfill(
            status=404, json={"message": "Hidden source title"}
        ),
        times=1,
    )
    button.click()
    dialog = page.get_by_role("dialog", name="Source citation")
    expect(dialog.get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )
    expect(dialog.get_by_text("Hidden source title")).to_have_count(0)
    close_citation(page, dialog, button)

    answer = question(
        page, json_file(EXAMPLES / "answerQuestion-request-ok.json")["question"]
    )
    expect(
        answer.get_by_text("Ordering obtains a legacy session token", exact=False)
    ).to_be_visible()
    button = answer.get_by_role("button", name="Open citation", exact=False)
    close_citation(page, open_citation(page, button), button)
    answer = question(
        page,
        json_file(EXAMPLES / "answerQuestion-request-unsupported.json")["question"],
    )
    expect(answer.get_by_text("Insufficient evidence", exact=True)).to_be_visible()
    expect(
        answer.get_by_role("button", name="Open citation", exact=False)
    ).to_have_count(0)

    check_highlighting(page)
    page.set_viewport_size({"width": 390, "height": 844})
    check_highlighting(page)
    check_mock_passage_search(page)
    check_mock_origin_search(page, screenshot)
    assert page.locator("body").evaluate(
        "(body) => body.scrollWidth === window.innerWidth"
    )
    page.get_by_role("button", name="Knowledge Hub", exact=True).click()
    page.get_by_role("button", name="Import Source", exact=True).click()
    expect(page.get_by_role("heading", name="Import a source")).to_be_visible()
    if screenshot:
        page.screenshot(
            path=str(screenshot.with_name(screenshot.stem + "-mobile.png")),
            full_page=True,
        )
    print(
        "P05 mocked journey passed: imports, status retry, search, answers, citations, and mobile."
    )


def connect(page, credential):
    page.get_by_label("API session credential").fill(credential)
    page.get_by_role("button", name="Connect", exact=True).click()
    expect(page.get_by_role("navigation", name="Workbench desks")).to_be_visible()


def check_scaffold(page):
    connect(page, "synthetic-scaffold-probe")
    with page.expect_response(
        lambda response: response.url.endswith("/api/workspace/search")
    ) as result:
        search(page, "ordering")
    assert result.value.status == 404, (
        "Expected the scaffold to lack the P05 search route."
    )
    expect(page.get_by_role("main").get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )
    print("P05 live HTTP probe reached the scaffold. P04 search is still missing.")


def verify_all_citations(page, region):
    expect(region.get_by_text("Citation unavailable", exact=True)).to_have_count(0)
    buttons = region.get_by_role("button", name="Open citation", exact=False)
    expect(buttons.first).to_be_visible(timeout=60_000)
    for button in buttons.all():
        close_citation(page, open_citation(page, button), button)
    return buttons.count()


def check_masked_citation(page, credential, restricted_id):
    bodies = []
    for evidence_id in (restricted_id, str(uuid4())):
        response = page.request.get(
            urljoin(page.url, f"/api/workspace/evidence/{quote(evidence_id, safe='')}"),
            headers={"Authorization": f"Bearer {credential}"},
        )
        assert response.status == 404, "Support must receive a masked citation error"
        body = response.json()
        assert body.pop("request_id"), "Missing correlation ID"
        bodies.append(body)
    assert bodies[0] == bodies[1] and bodies[0]["code"] == "not_found"
    print(
        "Support got indistinguishable errors for a restricted and an unknown citation."
    )


def check_live_passage_search(
    page, cases, credentials, restricted_hash, active_persona
):
    if active_persona != "persona_engineering":
        page.get_by_role("button", name="Disconnect").click()
        connect(page, credentials["persona_engineering"])
    for case_id in ("P02-A01", "P02-A03", "P02-A04"):
        case = cases[case_id]
        submitted = case["request"]["question"]
        answer = question(page, submitted)
        title = ABSTENTION_TITLES[case["expected"]["reason"]]
        expect(answer.get_by_role("heading", name=title, exact=True)).to_be_visible()
        results, hits = search_from_abstention(page, answer, submitted)
        if case_id == "P02-A03":
            assert hits, (
                "Expected passages for the conflicting token-lifetime question."
            )
            check_search_hit(page, results, hits, 0)

    submitted = cases["P02-P02"]["request"]["question"]
    restricted_query = "unmatched settlements"
    with page.expect_response(
        lambda response: response.url.endswith("/api/workspace/search")
    ) as engineering:
        results = search(page, restricted_query)
    assert engineering.value.ok
    hits = engineering.value.json()["hits"]
    index = next(
        i
        for i, hit in enumerate(hits)
        if hit["evidence"]["source"]["content_sha256"] == restricted_hash
    )
    restricted_title = hits[index]["evidence"]["source"]["title"]
    check_search_hit(page, results, hits, index)

    page.get_by_role("button", name="Disconnect").click()
    connect(page, credentials["persona_support"])
    expect(
        page.get_by_role("heading", name=restricted_title, exact=True)
    ).to_have_count(0)
    answer = question(page, submitted)
    expect(
        answer.get_by_role("heading", name="Insufficient evidence", exact=True)
    ).to_be_visible()
    results, hits = search_from_abstention(page, answer, submitted, restricted_query)
    assert not hits, "Support saw results for a restricted search."
    expect(results.get_by_text(restricted_title, exact=True)).to_have_count(0)

    answer = question(page, submitted)
    expect(
        answer.get_by_role("heading", name="Insufficient evidence", exact=True)
    ).to_be_visible()
    results, hits = search_from_abstention(page, answer, submitted, "ordering checkout")
    assert hits, "Support should find passages it can access."
    check_search_hit(page, results, hits, 0)
    print(
        "R2 live browser passed: all abstentions, exact citations and persona visibility."
    )


def check_live_origin_search(page, credentials, restricted_hash):
    page.get_by_role("button", name="Disconnect").click()
    connect(page, credentials["persona_engineering"])
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Search", exact=True).click()
    page.set_viewport_size({"width": 390, "height": 844})
    query = "unmatched settlements"
    results, hits = submit_origin_search(page, query, "markdown_upload", keyboard=True)
    index = next(
        i
        for i, hit in enumerate(hits)
        if hit["evidence"]["source"]["content_sha256"] == restricted_hash
    )
    restricted = hits[index]["evidence"]
    check_search_hit(page, results, hits, index)
    _, unfiltered = submit_origin_search(page, query)
    assert restricted["id"] in {hit["evidence"]["id"] for hit in unfiltered}

    page.get_by_role("button", name="Disconnect").click()
    support = credentials["persona_support"]
    connect(page, support)
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Search", exact=True).click()
    expect(page.get_by_label("Source origin")).to_have_value("")
    results, hidden = submit_origin_search(page, query, "markdown_upload")
    assert not hidden
    expect(
        results.get_by_text(restricted["source"]["title"], exact=True)
    ).to_have_count(0)
    check_masked_citation(page, support, restricted["id"])

    results, allowed = submit_origin_search(
        page, "ordering checkout", "markdown_upload"
    )
    assert allowed, "Support should find granted Markdown passages."
    check_search_hit(page, results, allowed, 0)
    assert page.locator("body").evaluate(
        "(body) => body.scrollWidth === window.innerWidth"
    )
    print(
        "R3 live browser passed: filtered Engineering and Support results, exact citations, restricted metadata and clearing."
    )


def check_live(page):
    expect(page.get_by_text("Live API", exact=True)).to_be_visible()
    expect(page.get_by_text("Mock workspace", exact=True)).to_have_count(0)
    credentials = {
        "persona_engineering": os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"],
        "persona_support": os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"],
    }
    active_persona = "persona_engineering"
    connect(page, credentials[active_persona])
    for path, key, ready in (
        (ORDERING, "ordering", "1 of 1"),
        (EXPORT, None, "6 of 6"),
    ):
        latest = import_file(page, path, key)
        expect(latest.get_by_role("status")).to_contain_text(ready, timeout=120_000)
        expect(latest.get_by_role("status")).to_contain_text("Import complete")
    query = json_file(EXAMPLES / "searchSources-request-ok.json")["query"]
    evidence_example = json_file(EXAMPLES / "getEvidence-response-ordering.json")
    results = search(page, query)
    expect(results.get_by_text(evidence_example["quote"], exact=False)).to_be_visible(
        timeout=60_000
    )
    search_citations = verify_all_citations(page, results)
    manifest = json_file(P02 / "manifest.json")
    reference_evidence = manifest["evidence"]
    version_hashes = {
        record["version_id"]: record["content_sha256"] for record in manifest["records"]
    }
    cases = {
        case["id"]: case
        for case in json_file(P02 / "gold" / "development.json")["cases"]
    }
    smoke_ids = json_file(P02 / "checks.json")["g1_smoke_case_ids"]
    seen_citations = 0
    failures = []
    engineering_citations = {}
    for case_id in smoke_ids:
        case = cases[case_id]
        if active_persona != case["persona"]:
            page.get_by_role("button", name="Disconnect").click()
            active_persona = case["persona"]
            connect(page, credentials[active_persona])
        with page.expect_response(
            lambda response: response.url.endswith("/api/workspace/questions"),
            timeout=60_000,
        ) as observed:
            answer = question(page, case["request"]["question"])
        assert observed.value.ok, f"{case_id}: question HTTP {observed.value.status}"
        response = observed.value.json()
        expected = case["expected"]
        expect(answer.get_by_role("status")).to_contain_text(
            "is ready.", timeout=60_000
        )
        abstention = next(
            (
                reason
                for reason, label in ABSTENTION_TITLES.items()
                if answer.get_by_text(label, exact=True).is_visible()
            ),
            None,
        )
        if expected["status"] == "abstained":
            if abstention != expected["reason"]:
                failures.append(f"{case_id}: expected {expected['reason']} abstention")
            expect(
                answer.get_by_role("button", name="Open citation", exact=False)
            ).to_have_count(0)
            for evidence_id in expected.get("forbidden_evidence_ids", []):
                evidence = reference_evidence[evidence_id]
                assert evidence["quote"] not in answer.inner_text()
        elif abstention:
            failures.append(f"{case_id}: expected an answer, got {abstention}")
        else:
            seen_citations += verify_all_citations(page, answer)
            expected_hashes = {
                version_hashes[reference_evidence[evidence_id]["version_id"]]
                for claim in expected["claims"]
                for evidence_id in claim["evidence_ids"]
            }
            cited_ids = {
                evidence_id
                for claim in response["claims"]
                for evidence_id in claim["evidence_ids"]
            }
            cited_hashes = {
                evidence["source"]["content_sha256"]
                for evidence in response["evidence"]
                if evidence["id"] in cited_ids
            }
            if not expected_hashes <= cited_hashes:
                failures.append(f"{case_id}: missing expected source versions")
            if active_persona == "persona_engineering":
                engineering_citations.update(
                    {
                        item["source"]["content_sha256"]: item["id"]
                        for item in response["evidence"]
                        if item["id"] in cited_ids
                    }
                )
    [restricted] = cases["P02-P02"]["expected"]["forbidden_evidence_ids"]
    restricted_hash = version_hashes[reference_evidence[restricted]["version_id"]]
    if restricted_hash in engineering_citations:
        check_masked_citation(
            page, credentials["persona_support"], engineering_citations[restricted_hash]
        )
    else:
        failures.append(
            "P02-P02: Engineering did not resolve the known restricted citation"
        )
    print(
        f"P05 live browser: {len(smoke_ids) - len(failures)}/{len(smoke_ids)} "
        f"question cases matched, with {search_citations} search citations "
        f"and {seen_citations} answer citations opened."
    )
    print("Grade factual support and permission coverage separately.")
    assert not failures, "\n".join(failures)
    check_live_passage_search(page, cases, credentials, restricted_hash, active_persona)
    check_live_origin_search(page, credentials, restricted_hash)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "scaffold", "live"))
    parser.add_argument("--base", default="http://127.0.0.1:3105")
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            page = browser.new_page(viewport={"width": 1360, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(args.base, wait_until="networkidle")
            if args.mode == "mock":
                check_mock(page, args.screenshot)
            elif args.mode == "scaffold":
                check_scaffold(page)
            else:
                check_live(page)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
