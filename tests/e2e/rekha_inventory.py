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
        page.clock.install()
        page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=args.base)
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
        assert len(original) == 11 and original.endswith("...")
        copy = row.get_by_role("button", name=f"Copy version ID for {key}")
        copy.click()
        expect(page.get_by_role("status").filter(has_text="Version ID copied.")).to_be_visible()
        full_version = page.evaluate("navigator.clipboard.readText()")
        assert len(full_version) == 36 and full_version.startswith(original[:-3])
        copy.focus()
        page.keyboard.press("Tab")
        expect(row.locator("time")).to_be_focused()
        exact_time = row.locator("time").evaluate("el => new Date(el.dateTime).toLocaleString('en-GB')")
        expect(page.get_by_role("tooltip")).to_have_text(exact_time)
        page.keyboard.press("Escape")
        expect(page.get_by_role("tooltip")).to_have_count(0)
        expect(row.locator("time")).to_have_text("Just now")
        page.clock.fast_forward(120_000)
        expect(row.locator("time")).to_have_text("2m ago")
        page.clock.resume()

        page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('denied')); }")
        copy.click()
        expect(page.get_by_role("status").filter(has_text="Could not copy.")).to_contain_text(full_version)
        refresh = page.get_by_role("button", name="Refresh documents", exact=True)
        held = []
        failing = False

        def unavailable(route):
            if failing:
                route.fulfill(status=503, json={})
            else:
                held.append(route)

        page.route("**/api/workspace/documents?*", unavailable)
        refresh.click()
        expect(refresh).to_be_disabled()
        assert held
        failing = True
        for route in held:
            route.fulfill(status=503, json={})
        expect(page.get_by_role("region", name="Documents").get_by_role("alert")).to_be_visible()
        page.unroute("**/api/workspace/documents?*", unavailable)
        with page.expect_response("**/api/workspace/documents?*"):
            refresh.click()
        row = document_row(page, key)
        row.get_by_role("button", name=f"Replace {key}").click()
        expect(page.get_by_role("dialog", name="Replace source")).to_be_visible()
        page.get_by_label("Source file").set_input_files(source("Second version"))
        expect(page.get_by_label("Source key")).to_have_value(key)
        page.get_by_role("button", name="Import source", exact=True).click()
        expect(job.get_by_role("status")).to_contain_text("Import complete")
        row = document_row(page, key)
        expect(row.locator("code")).not_to_have_text(original)
        rows = page.locator(".inventory-table tbody tr")
        heights = rows.evaluate_all("rows => rows.map(row => row.getBoundingClientRect().height)")
        replace_button = row.get_by_role("button", name=f"Replace {key}")
        delete_button = row.get_by_role("button", name=f"Delete {key}")
        assert replace_button.bounding_box()["height"] == 32
        assert delete_button.bounding_box()["height"] == 32
        delete_button.focus()
        page.keyboard.press("Enter")
        confirmation = page.get_by_role("dialog", name="Delete document?")
        expect(confirmation).to_be_visible()
        expect(confirmation.get_by_role("button", name="Cancel", exact=True)).to_be_focused()
        expect(confirmation).to_contain_text(key)
        assert rows.evaluate_all("rows => rows.map(row => row.getBoundingClientRect().height)") == heights
        confirmation.get_by_role("button", name="Cancel", exact=True).click()
        expect(confirmation).not_to_be_visible()
        expect(delete_button).to_be_focused()
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
        expect(confirmation).not_to_be_visible()
        expect(delete_button).to_be_focused()

        deletes = []
        page.route("**/api/workspace/documents/*", lambda route: deletes.append(route))
        delete_button.click()
        confirm = confirmation.get_by_role("button", name="Delete", exact=True)
        confirm.click()
        expect(confirmation.get_by_role("status")).to_have_text("Deleting document…")
        expect(confirm).to_be_disabled()
        expect(confirmation.get_by_role("button", name="Cancel", exact=True)).to_be_disabled()
        page.keyboard.press("Escape")
        expect(confirmation).to_be_visible()
        assert rows.evaluate_all("rows => rows.map(row => row.getBoundingClientRect().height)") == heights
        assert len(deletes) == 1
        deletes[0].fulfill(status=503, json={})
        expect(confirmation.get_by_role("alert")).to_be_visible()
        assert rows.evaluate_all("rows => rows.map(row => row.getBoundingClientRect().height)") == heights
        page.unroute("**/api/workspace/documents/*")
        confirm.click()
        expect(row).to_have_count(0)
        expect(refresh).to_be_enabled()
        expect(page.get_by_role("heading", name="Documents", exact=True)).to_be_focused()
        page.screenshot(path="/tmp/rekha-inventory-desktop.png", full_page=True)
        page.get_by_role("switch", name="Dark mode").click()
        page.evaluate("() => Promise.all(document.getAnimations().map(animation => animation.finished.catch(() => {})))")
        page.screenshot(path="/tmp/rekha-inventory-light.png", full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.get_by_role("button", name="Import Source", exact=True)).to_be_visible()
        assert page.locator("body").evaluate("body => body.scrollWidth === window.innerWidth")
        page.screenshot(path="/tmp/rekha-inventory-mobile.png", full_page=True)
        touch = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        mobile = touch.new_page()
        mobile.goto(args.base, wait_until="networkidle")
        connect(mobile, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        mobile.get_by_role("button", name="Knowledge Hub", exact=True).click()
        actions = mobile.locator(".inventory-actions").first
        expect(actions).to_be_visible()
        assert actions.locator("button").evaluate_all("buttons => buttons.every(button => button.getBoundingClientRect().height >= 44)")
        touch.close()
        browser.close()
    print("Rekha live inventory passed: import/replacement, metadata/copy, refresh recovery, stable delete confirmation, and mobile.")


if __name__ == "__main__":
    main()
