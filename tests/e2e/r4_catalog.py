"""Verify synthetic Backstage import, filtering, and field citations."""

import argparse
import os
import shutil
from hashlib import sha256

from p05_workspace import (
    EXAMPLES,
    close_citation,
    connect,
    json_file,
    open_citation,
    select_file,
    submit_origin_search,
)
from p07b_impact import lookup, submit
from playwright.sync_api import expect, sync_playwright

CATALOG = json_file(EXAMPLES / "createIngestion-request-catalog.json")["file"]
QUERY = "commerce/checkout"
ROOT = "component:commerce/identity"
ORIGIN = "catalog_import"


def import_catalog(page, text, suffix="yaml"):
    select_file(
        page,
        {
            "name": f"catalog.{suffix}",
            "mimeType": "application/yaml",
            "buffer": text.encode(),
        },
    )
    expect(page.get_by_label("Source key")).to_have_count(0)
    with page.expect_response("**/api/workspace/ingestions") as observed:
        page.get_by_role("button", name="Import source", exact=True).click()
    assert observed.value.status == 202
    assert observed.value.request.headers["content-type"].startswith(
        "multipart/form-data;"
    )
    latest = page.get_by_role("region", name="Latest import")
    expect(latest.get_by_role("status")).to_contain_text(
        "Import complete", timeout=30_000
    )
    expect(latest.get_by_role("status")).to_contain_text("1 of 1 sources ready")


def catalog_search(page, text=None):
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Search", exact=True).click()
    results, hits = submit_origin_search(page, QUERY, ORIGIN)
    if text is None:
        assert not hits
        return None
    assert hits
    first = hits[0]["evidence"]
    assert all(
        item["evidence"]["source"]["content_sha256"]
        == sha256(text.encode()).hexdigest()
        for item in hits
    )
    trigger = results.get_by_role("button", name="Open citation", exact=False).first
    return first, trigger


def check_fields(page, text):
    page.get_by_role("button", name="Impact Studio", exact=True).click()
    [root] = [item for item in lookup(page, ROOT) if item["name"] == ROOT]
    page.get_by_label("Changed entity").select_option(root["id"])
    analysis = submit(
        page,
        {
            "change": "Rotate catalog identity credentials",
            "environment": "production",
            "as_of": "2026-11-23T10:00:00Z",
            "max_depth": 3,
        },
    )
    assert len(analysis["paths"]) == 1
    path = page.locator(".impact-path")
    expect(path.get_by_role("heading")).to_have_text(
        "Direct path to component:commerce/checkout"
    )
    citations = []
    for label, quote, field in (
        ("dependency", "component:identity", "/1/spec/dependsOn/0"),
        ("owner", "group:platform", "/1/spec/owner"),
    ):
        trigger = path.get_by_role("button", name=f"Open {label} evidence", exact=True)
        with page.expect_response("**/api/workspace/evidence/*") as observed:
            dialog = open_citation(page, trigger)
        evidence = observed.value.json()
        locator = evidence["locator"]
        assert locator["field_path"] == field
        assert text[locator["start_char"] : locator["end_char"]] == quote
        assert evidence["source"]["content_sha256"] == sha256(text.encode()).hexdigest()
        expect(dialog.get_by_text("Backstage catalog", exact=True)).to_be_visible()
        expect(dialog.get_by_text(field, exact=True)).to_be_visible()
        expect(
            dialog.get_by_text(evidence["source"]["version_id"], exact=True)
        ).to_be_visible()
        expect(dialog.locator("blockquote")).to_have_text(quote)
        close_citation(page, dialog, trigger)
        citations.append(evidence)
    assert citations[0]["source"] == citations[1]["source"]
    return citations


def switch(page, credential):
    page.get_by_role("button", name="Disconnect").click()
    connect(page, credential)


def set_grant(document_id, granted):
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        if granted:
            connection.execute(
                "INSERT INTO document_grants (document_id, principal_id) VALUES (%s, 'support')",
                (document_id,),
            )
        else:
            connection.execute(
                "DELETE FROM document_grants WHERE document_id = %s AND principal_id = 'support'",
                (document_id,),
            )


def assert_unavailable(page, base, citations, credential):
    for citation in citations:
        response = page.request.get(
            f"{base}/api/workspace/evidence/{citation['id']}",
            headers={"Authorization": f"Bearer {credential}"},
        )
        assert response.status == 404
        assert response.json()["code"] == "not_found"
        assert citation["source"]["title"] not in response.text()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    base = args.base.rstrip("/")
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
        live = args.mode == "live"
        if live:
            engineering = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
            support = os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"]
            connect(page, engineering)
        import_catalog(page, CATALOG)
        catalog_search(page, CATALOG)
        citations = check_fields(page, CATALOG)
        if live:
            document_id = citations[0]["source"]["document_id"]
            switch(page, support)
            catalog_search(page)
            assert_unavailable(page, base, citations, support)
            set_grant(document_id, True)
            catalog_search(page, CATALOG)
            assert check_fields(page, CATALOG) == citations
            set_grant(document_id, False)
            catalog_search(page)
            assert_unavailable(page, base, citations, support)
            switch(page, engineering)
            updated = CATALOG.replace(
                "  lifecycle: production", "  lifecycle: experimental", 1
            )
            assert updated != CATALOG
            import_catalog(page, updated, "yml")
            assert_unavailable(page, base, citations, engineering)
            updated_citations = check_fields(page, updated)
            assert updated_citations[0]["source"]["document_id"] == document_id
            assert (
                updated_citations[0]["source"]["version_id"]
                != citations[0]["source"]["version_id"]
            )
            _, trigger = catalog_search(page, updated)
            dialog = open_citation(page, trigger)
            dialog.get_by_role("button", name="Delete this source").click()
            page.get_by_role("dialog", name="Delete source?").get_by_role(
                "button", name="Delete source", exact=True
            ).click()
            expect(
                page.get_by_role("region", name="Source cleanup").get_by_role("status")
            ).to_contain_text("Cleanup complete", timeout=30_000)
            catalog_search(page)
            assert_unavailable(page, base, updated_citations, engineering)
        assert page.locator("body").evaluate(
            "(body) => body.scrollWidth === window.innerWidth"
        )
        print(
            f"R4 {args.mode}: catalog upload, origin filter, and both exact field citations passed."
        )
        if live:
            print("R4 live: grants, revocation, replacement and deletion passed.")


if __name__ == "__main__":
    main()
