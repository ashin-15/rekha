"""Verify bulk removal against an empty, disposable live workspace."""

import argparse
import os
import shutil
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from p05_workspace import connect, import_file, search
from playwright.sync_api import expect, sync_playwright

DOCUMENTS = "**/api/workspace/documents?*"
DELETE = "**/api/workspace/documents/*"
QUERY = "Saltmarsh calibration"


def import_source(page, key):
    return import_file(
        page,
        {
            "name": f"{key}.md",
            "mimeType": "text/markdown",
            "buffer": f"# {key}\n\n{QUERY} requires a periodic review.\n".encode(),
        },
        key,
    )


def run(page, base):
    page.goto(base, wait_until="networkidle")
    connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
    hub = page.get_by_role("button", name="Knowledge Hub", exact=True)
    hub.click()
    documents = page.get_by_role("region", name="Documents")
    clear = documents.get_by_role("button", name="Clear imported documents")
    empty = documents.get_by_text("No documents are visible in this workspace.")
    expect(empty).to_be_visible()
    expect(clear).to_be_disabled()

    def add_source(index):
        return import_source(page, f"clear-{index}-{uuid4().hex}")

    expect(add_source(0).get_by_role("status")).to_contain_text("Import complete")
    expect(clear).to_be_enabled()
    held_import = []
    page.route(
        "**/api/workspace/ingestions", lambda route: held_import.append(route), times=1
    )
    job = add_source(1)
    expect(clear).to_be_disabled()
    assert len(held_import) == 1
    held_import[0].continue_()
    expect(job.get_by_role("status")).to_contain_text("Import complete")
    expect(clear).to_be_enabled()
    expect(add_source(2).get_by_role("status")).to_contain_text("Import complete")
    expect(clear).to_be_enabled()

    with page.expect_response("**/api/workspace/search") as response:
        search(page, QUERY)
    assert len(response.value.json()["hits"]) == 3
    hub.click()

    pages = []
    writes = []
    held_delete = []
    protected_id = str(uuid4())
    readonly_id = str(uuid4())
    fail_page = False
    fail_delete = True

    def paginate(route):
        url = route.request.url
        if parse_qs(urlsplit(url).query).get("limit") != ["100"]:
            route.continue_()
            return
        pages.append(url)
        if fail_page and "cursor=" in url:
            route.fulfill(status=503, json={})
            return
        response = route.fetch(url=url.replace("limit=100", "limit=1"))
        data = response.json()
        if "cursor=" not in url and data["items"]:
            item = data["items"][0]
            data["items"].extend(
                [
                    {
                        **item,
                        "id": protected_id,
                        "origin": "webdav",
                        "can_delete": True,
                    },
                    {**item, "id": readonly_id, "can_delete": False},
                ]
            )
        route.fulfill(response=response, json=data)

    def delete(route):
        document_id = route.request.url.rsplit("/", 1)[-1]
        assert document_id not in {protected_id, readonly_id}
        writes.append(document_id)
        if len(writes) == 1:
            held_delete.append(route)
        elif fail_delete and len(writes) == 2:
            route.fulfill(status=503, json={})
        else:
            route.continue_()

    page.route(DOCUMENTS, paginate)
    page.route(DELETE, delete)
    dialog = page.get_by_role("dialog", name="Clear imported documents?")
    cancel = dialog.get_by_role("button", name="Cancel", exact=True)
    confirm = dialog.get_by_role("button", name="Clear documents", exact=True)
    clear.click()
    expect(cancel).to_be_focused()
    expect(dialog).to_contain_text("3 documents will be removed.")
    assert len(pages) == 3
    page.keyboard.press("Escape")
    expect(dialog).not_to_be_visible()
    expect(clear).to_be_focused()
    assert writes == []

    fail_page = True
    clear.click()
    expect(
        page.get_by_role("alert").filter(
            has_text="Could not read the full document inventory."
        )
    ).to_be_visible()
    assert writes == []
    fail_page = False

    clear.click()
    expect(dialog).to_contain_text("3 documents will be removed.")
    confirm.click()
    expect(dialog).to_contain_text("Clearing documents… 0 of 3 processed.")
    expect(confirm).to_be_disabled()
    page.keyboard.press("Escape")
    expect(dialog).to_be_visible()
    assert len(held_delete) == 1 and len(writes) == 1
    held_delete[0].continue_()
    expect(
        page.get_by_role("alert").filter(has_text="Clearing stopped.")
    ).to_be_visible()
    expect(
        page.get_by_role("status").filter(has_text="accepted for removal")
    ).to_contain_text("1 of 3")
    assert len(writes) == 2
    expect(documents.get_by_role("row")).to_have_count(3)  # Header and two documents.

    fail_delete = False
    clear.click()
    expect(dialog).to_contain_text("2 documents will be removed.")
    confirm.click()
    expect(
        page.get_by_role("status").filter(has_text="accepted for removal")
    ).to_contain_text("2 of 2")
    expect(empty).to_be_visible()
    expect(clear).to_be_disabled()
    assert len(writes) == 4 and len(set(writes)) == 3
    assert writes[0] not in writes[1:]

    page.reload(wait_until="networkidle")
    connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
    hub.click()
    expect(empty).to_be_visible()
    with page.expect_response("**/api/workspace/search") as response:
        search(page, QUERY)
    assert response.value.json()["hits"] == []
    job = import_source(page, f"reimport-{uuid4().hex}")
    expect(job.get_by_role("status")).to_contain_text("Import complete")
    expect(clear).to_be_enabled()

    def make_inventory_read_only(route):
        response = route.fetch()
        data = response.json()
        for item in data["items"]:
            item["can_delete"] = False
            item["replacement_format"] = None
        route.fulfill(response=response, json=data)

    page.unroute(DOCUMENTS, paginate)
    page.route(DOCUMENTS, make_inventory_read_only)
    refresh = page.get_by_role("button", name="Refresh documents")
    with page.expect_response(DOCUMENTS):
        refresh.click()
    expect(refresh).to_be_enabled()
    expect(documents.get_by_role("row")).to_have_count(2)
    expect(clear).to_be_disabled()
    assert len(writes) == 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            run(browser.new_page(), args.base)
        finally:
            browser.close()
    print(
        "Clear imports passed: pagination, protected sources, cancel, partial failure, retry, search, and reimport."
    )


if __name__ == "__main__":
    main()
