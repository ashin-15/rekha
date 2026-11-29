"""Verify the document inventory lifecycle against a disposable live workspace."""

import argparse
import os
import shutil
from uuid import uuid4

from p05_workspace import connect, import_file
from playwright.sync_api import expect, sync_playwright


def source(text):
    return {
        "name": "inventory.md",
        "mimeType": "text/markdown",
        "buffer": f"# {text}\n\nThe inventory retains immutable versions.".encode(),
    }


def document_row(page, title):
    inventory = page.get_by_role("region", name="Documents")
    row = inventory.get_by_role("row").filter(has_text=title)
    more = inventory.get_by_role("button", name="Load more documents")
    expect(inventory.get_by_role("table")).to_be_visible()
    while not row.count() and more.count():
        with page.expect_response("**/api/workspace/documents?*"):
            more.click()
        expect(inventory.get_by_text("Loading documents…")).to_have_count(0)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3152")
    args = parser.parse_args()
    key = f"inventory-{uuid4().hex}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(args.base)
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        import_button = page.get_by_role("button", name="Import Source", exact=True)
        import_button.click()
        dialog = page.get_by_role("dialog", name="Import a source", exact=True)
        expect(dialog).to_be_visible()
        expect(page.get_by_label("Source file")).to_be_focused()
        page.get_by_role("button", name="Import source", exact=True).click()
        expect(dialog.get_by_role("alert")).to_contain_text("Choose Markdown")
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        expect(import_button).to_be_focused()
        job = import_file(page, source("First version"), key)
        expect(dialog).not_to_be_visible()
        expect(job.get_by_role("status")).to_contain_text("Import complete")
        row = document_row(page, key)
        expect(row).to_contain_text("Indexed")
        original = row.locator("code").inner_text()
        row.get_by_role("button", name=f"Replace {key}").click()
        expect(page.get_by_role("dialog", name="Replace source")).to_be_visible()
        page.get_by_label("Source file").set_input_files(source("Second version"))
        expect(page.get_by_label("Source key")).to_have_value(key)
        page.get_by_role("button", name="Import source", exact=True).click()
        expect(job.get_by_role("status")).to_contain_text("Import complete")
        row = document_row(page, key)
        expect(row.locator("code")).not_to_have_text(original)
        row.get_by_role("button", name=f"Delete {key}").click()
        row.get_by_role("button", name="Confirm delete").click()
        expect(row).to_have_count(0)
        browser.close()
    print("Rekha live inventory lifecycle passed.")


if __name__ == "__main__":
    main()
