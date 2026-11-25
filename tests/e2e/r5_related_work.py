"""Verify the related-work disclosure, exact citations, and impact isolation."""

import argparse
import os
import shutil
from pathlib import Path

from p05_workspace import (
    EXAMPLES,
    close_citation,
    connect,
    import_file,
    json_file,
    open_citation,
)
from p07b_impact import lookup, submit
from playwright.sync_api import expect, sync_playwright
from r4_catalog import assert_unavailable, import_catalog, set_grant, switch

ENTITY = "component:commerce/checkout"
PAYMENTS = "api:commerce/payments"
WORK = "**/api/workspace/entities/*/related-work?*"
EXAMPLE = json_file(EXAMPLES / "listRelatedWork-response-ok.json")
ROOT = EXAMPLE["entity_id"]
TITLES = {
    "consumes_api": "Consumes API",
    "provides_api": "Provides API",
    "ticket_context": "Checkout rehearsal",
    "decision_context": "r5_checkout_decision",
}
EXACT = {
    "consumes_api": "api-consumer",
    "provides_api": "api-provider",
    "ticket_context": "ticket",
    "decision_context": "decision",
}
CHANGE = {
    "change": "Rotate catalog credentials",
    "environment": "production",
    "as_of": "2026-11-23T10:00:00Z",
    "max_depth": 3,
}


def sample(name):
    return json_file(EXAMPLES / f"createIngestion-request-related-{name}.json")


def import_document(page, sample_file, extension):
    status = import_file(
        page,
        {
            "name": f"related.{extension}",
            "mimeType": "application/octet-stream",
            "buffer": sample_file["file"].encode(),
        },
        sample_file.get("source_key"),
    )
    expect(status.get_by_role("status")).to_contain_text(
        "Import complete", timeout=30_000
    )


def select_entity(page, name, entity_id=None):
    page.get_by_role("button", name="Impact Studio", exact=True).click()
    [entity] = [
        item
        for item in lookup(page, name)
        if item["name"] == name and (entity_id is None or item["id"] == entity_id)
    ]
    page.get_by_label("Changed entity").select_option(entity["id"])
    return entity


def open_work(page, entity, expected_types):
    shell = page.locator(".related-work")
    summary = shell.locator("summary")
    expect(summary).to_have_text(f"Related work for {entity['name']}")
    with page.expect_response(WORK) as observed:
        summary.press("Enter")
    assert observed.value.ok
    response = observed.value.json()
    assert response["entity_id"] == entity["id"]
    assert [item["type"] for item in response["items"]] == expected_types
    expect(shell.get_by_role("listitem")).to_have_count(len(expected_types))
    return shell, response


def cited_item(page, shell, item, title):
    row = shell.get_by_role("listitem").filter(
        has=page.get_by_role("heading", name=title, exact=True)
    )
    trigger = row.get_by_role("button", name="Open related citation")
    with page.expect_response(
        f"**/api/workspace/evidence/{item['evidence_id']}"
    ) as observed:
        dialog = open_citation(page, trigger)
    citation = observed.value.json()
    expected = json_file(
        EXAMPLES / f"getEvidence-response-related-{EXACT[item['type']]}.json"
    )
    assert citation["locator"] == expected["locator"]
    assert citation["quote"] == expected["quote"]
    assert citation["source"]["content_sha256"] == expected["source"]["content_sha256"]
    expect(dialog.locator("blockquote")).to_have_text(expected["quote"])
    expect(
        dialog.get_by_text(citation["source"]["version_id"], exact=True)
    ).to_be_visible()
    if field := expected["locator"].get("field_path"):
        expect(dialog.get_by_text(field, exact=True)).to_be_visible()
    return citation, dialog, trigger


def check_associations(page, checkout):
    shell, first = open_work(
        page, checkout, ["consumes_api", "decision_context", "provides_api"]
    )
    end = shell.get_by_role("button", name="More related work")
    with page.expect_response(WORK) as observed:
        end.press("Enter")
    assert observed.value.ok
    final = observed.value.json()
    assert final["next_cursor"] is None
    assert [item["type"] for item in final["items"]] == ["ticket_context"]
    expect(shell.get_by_role("listitem")).to_have_count(4)
    expect(shell.get_by_role("button", name="Refresh related work")).to_be_focused()
    citations = {}
    for item in first["items"] + final["items"]:
        kind = item["type"]
        citation, dialog, trigger = cited_item(page, shell, item, TITLES[kind])
        close_citation(page, dialog, trigger)
        citations[kind] = citation
    return citations


def check_reverse_direction(page, checkout):
    api = select_entity(page, PAYMENTS)
    assert submit(page, CHANGE)["paths"] == []
    shell, page_data = open_work(page, api, ["consumes_api"])
    [item] = page_data["items"]
    assert (item["component_entity_id"], item["api_entity_id"]) == (
        checkout["id"],
        api["id"],
    )
    _, dialog, trigger = cited_item(page, shell, item, "Consumed by component")
    close_citation(page, dialog, trigger)


def check_empty(page, mock):
    entity_name = "Production Auth API" if mock else "component:sandbox-tools/identity"
    entity = select_entity(page, entity_name)
    shell, _ = open_work(page, entity, [])
    expect(shell.get_by_role("status")).to_have_text("No visible related work.")


def check_lifecycle(page, base, checkout, citations, engineering, support):
    catalog_doc = citations["consumes_api"]["source"]["document_id"]
    decision = citations["decision_context"]
    ticket = citations["ticket_context"]
    switch(page, support)
    page.get_by_role("button", name="Impact Studio", exact=True).click()
    assert not lookup(page, ENTITY)
    hidden = {"Authorization": f"Bearer {support}"}
    errors = [
        page.request.get(
            f"{base}/api/workspace/entities/{root}/related-work", headers=hidden
        )
        for root in (checkout["id"], "ent_unknown")
    ]
    assert all(error.status == 404 for error in errors)
    assert {
        key: value for key, value in errors[0].json().items() if key != "request_id"
    } == {key: value for key, value in errors[1].json().items() if key != "request_id"}
    set_grant(catalog_doc, True)
    select_entity(page, ENTITY, ROOT)
    shell, _ = open_work(page, checkout, ["consumes_api", "provides_api"])
    assert_unavailable(page, base, [decision, ticket], support)
    for citation in (decision, ticket):
        set_grant(citation["source"]["document_id"], True)
    with page.expect_response(WORK):
        shell.get_by_role("button", name="Refresh related work").click()
    expect(
        shell.get_by_role("heading", name=TITLES["decision_context"])
    ).to_be_visible()
    set_grant(decision["source"]["document_id"], False)
    with (
        page.expect_response(
            lambda r: "/related-work?" in r.url and r.status == 422
        ) as stale,
        page.expect_response(lambda r: "/related-work?" in r.url and r.ok) as refreshed,
    ):
        shell.get_by_role("button", name="More related work").click()
    assert "cursor=" in stale.value.url and "cursor=" not in refreshed.value.url
    expect(shell.get_by_role("listitem")).to_have_count(3)
    expect(shell.get_by_role("heading", name=TITLES["decision_context"])).to_have_count(
        0
    )
    expect(shell.get_by_role("heading", name=TITLES["ticket_context"])).to_be_visible()
    assert_unavailable(page, base, [decision], support)

    switch(page, engineering)
    import_document(page, {**sample("decision"), "file": "# Decision moved\n"}, "md")
    assert_unavailable(page, base, [decision], engineering)
    select_entity(page, ENTITY, ROOT)
    shell, updated = open_work(
        page, checkout, ["consumes_api", "provides_api", "ticket_context"]
    )
    _, dialog, _ = cited_item(
        page, shell, updated["items"][-1], TITLES["ticket_context"]
    )
    dialog.get_by_role("button", name="Delete this source").click()
    page.get_by_role("dialog", name="Delete source?").get_by_role(
        "button", name="Delete source", exact=True
    ).click()
    expect(
        page.get_by_role("region", name="Source cleanup").get_by_role("status")
    ).to_contain_text("Cleanup complete", timeout=30_000)
    assert_unavailable(page, base, [ticket], engineering)
    select_entity(page, ENTITY, ROOT)
    open_work(page, checkout, ["consumes_api", "provides_api"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", required=True)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    base = args.base.rstrip("/")
    mock = args.mode == "mock"
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(
            executable_path=shutil.which("chromium"),
            headless=True,
        ) as browser,
    ):
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(base)
        page.wait_for_load_state("networkidle")
        if not mock:
            engineering = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
            support = os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"]
            connect(page, engineering)
            import_catalog(page, sample("catalog")["file"])
            import_document(page, sample("ticket"), "json")
            import_document(page, sample("decision"), "md")
        requests = []

        def record(request):
            if "/related-work?" in request.url:
                requests.append(request.url)

        page.on("request", record)
        checkout = select_entity(page, ENTITY, ROOT)
        assert not submit(page, CHANGE)["paths"]
        assert not requests
        citations = check_associations(page, checkout)
        assert page.locator("body").evaluate(
            "(body) => body.scrollWidth === window.innerWidth"
        )
        if args.screenshot:
            page.locator(".related-work").screenshot(path=args.screenshot)
        check_reverse_direction(page, checkout)
        if not mock:
            identity = select_entity(page, "component:commerce/identity")
            analysis = submit(page, CHANGE)
            assert [path["entity_ids"] for path in analysis["paths"]] == [
                [identity["id"], checkout["id"]]
            ]
            assert all(edge["relation"] == "depends_on" for edge in analysis["edges"])
        check_empty(page, mock)
        if not mock:
            check_lifecycle(page, base, checkout, citations, engineering, support)
        print(
            f"R5 {args.mode}: four exact citations, reverse direction, pagination, empty state, and impact isolation passed."
        )
        if not mock:
            print(
                "R5 live: masked roots, grant revocation, stale pagination, replacement, and deletion passed."
            )


if __name__ == "__main__":
    main()
