"""Verify UI-05 through real intake/graph APIs in isolated synthetic workspaces.

Requires the API's AIGNITE_WORKSPACE_SIGNING_SECRET and a demo-login web origin.
No existing account or demo workspace is modified. Credentials stay in memory.
"""

import argparse
import hashlib
import hmac
import os
import re
from pathlib import Path
import secrets
import shutil
import time

from playwright.sync_api import expect, sync_playwright
from p05_workspace import ORDERING, close_citation, connect, import_file, open_citation


def credential(namespace, key):
    payload = f"workspace-v1.{namespace}.{int(time.time()) + 60}"
    signature = hmac.digest(key.encode(), payload.encode(), "sha256").hex()
    return f"{payload}.{signature}"


def session(browser, base, key):
    namespace = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    # Refresh the supported short-lived workspace credential per request,
    # including worker polling during a remote database import.
    page.route("**/api/workspace/**", lambda route: route.continue_(headers={
        **route.request.headers, "authorization": f"Bearer {credential(namespace, key)}",
    }))
    page.goto(base + "/knowledge-graph")
    connect(page, credential(namespace, key))
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3107")
    parser.add_argument("--screenshots", type=Path, default=Path("/tmp/ui05-live"))
    args = parser.parse_args()
    key = os.environ["AIGNITE_WORKSPACE_SIGNING_SECRET"]
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = session(browser, args.base, key)
        expect(page.get_by_text("No entities are visible in this workspace.", exact=False)).to_be_visible(timeout=30000)
        latest = import_file(page, ORDERING, key=f"ui05-live-{secrets.token_hex(8)}")
        expect(latest.get_by_role("status")).to_contain_text(re.compile("Import complete|Import failed|Import partial"), timeout=180000)
        assert "Import complete" in latest.inner_text(), latest.text_content()
        page.get_by_role("button", name="Knowledge Graph", exact=True).click()
        choices = page.get_by_role("list", name="Starter entities")
        expect(choices.get_by_role("button").first).to_be_visible(timeout=30000)
        assert 1 <= choices.get_by_role("button").count() <= 4
        page.get_by_label("Find an entity").fill("Production Auth API")
        page.get_by_role("button", name="Find entities", exact=True).click()
        page.get_by_role("button", name="Production Auth API", exact=True).click()
        expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible(timeout=30000)
        relationships = page.get_by_role("region", name="Entity relationships")
        relationships.locator("summary").click()
        evidence = relationships.get_by_role("button", name="Open relationship evidence").first
        dialog = open_citation(page, evidence)
        expect(dialog).to_contain_text("Ordering service requests")
        page.screenshot(path=str(args.screenshots / "graph-citation.png"), full_page=True)
        close_citation(page, dialog, evidence)
        # A separate account namespace cannot see the imported entities.
        other = session(browser, args.base, key)
        expect(other.get_by_text("No entities are visible in this workspace.", exact=False)).to_be_visible(timeout=30000)
        other.get_by_label("Find an entity").fill("Production Auth API")
        other.get_by_role("button", name="Find entities", exact=True).click()
        expect(other.get_by_text("No matching entities.", exact=True)).to_be_visible(timeout=30000)
        other.close()
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        inventory = page.get_by_role("region", name="Documents")
        delete = inventory.get_by_role("button", name=re.compile(r"^Delete "))
        expect(delete).to_have_count(1)
        delete.click()
        dialog = page.get_by_role("dialog", name="Delete document?", exact=True)
        dialog.get_by_role("button", name="Delete", exact=True).click()
        expect(dialog).to_be_hidden(timeout=30000)
        page.get_by_role("button", name="Knowledge Graph", exact=True).click()
        expect(page.get_by_text("No entities are visible in this workspace.", exact=False)).to_be_visible(timeout=30000)
        browser.close()
    print("UI-05 live synthetic intake, starter entities, search, map, citation, account isolation, and deletion passed.")


if __name__ == "__main__":
    main()
