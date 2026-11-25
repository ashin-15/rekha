"""Verify live Knowledge Graph relationships and citations with the P02 seed."""

import argparse
import os
import shutil

from p05_workspace import close_citation, connect, open_citation
from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3152")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.goto(args.base + "/knowledge-graph")
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        page.get_by_label("Find an entity").fill("Production Auth API")
        page.get_by_role("button", name="Find entities").click()
        page.get_by_role("button", name="Production Auth API", exact=True).click()
        relationships = page.get_by_role("region", name="Entity relationships")
        ordering = relationships.get_by_role("listitem").filter(
            has_text="Ordering depends on"
        )
        citation = ordering.first.get_by_role(
            "button", name="Open relationship evidence"
        ).first
        dialog = open_citation(page, citation)
        expect(dialog).to_contain_text("Ordering")
        close_citation(page, dialog, citation)
        expand = ordering.first.get_by_role("button", name="Explore", exact=False).first
        entity_name = expand.inner_text()
        with page.expect_response(
            "**/api/workspace/entities/*/graph?depth=1"
        ) as expansion:
            expand.click()
        assert expansion.value.ok
        expect(
            relationships.get_by_text(f"Selected: {entity_name}", exact=False)
        ).to_be_visible()
        expect(ordering.first).to_be_visible()
        relationships.get_by_role("button", name="Show relationship map").click()
        expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible()
        page.get_by_role("button", name="Overview", exact=True).click()
        gap_count = page.get_by_role("button", name="Open ownership gaps")
        expect(gap_count).to_be_visible()
        with page.expect_response("**/api/workspace/issues?*") as filtered:
            gap_count.click()
        assert filtered.value.ok
        expect(page.get_by_label("Finding type")).to_have_value("ownership_gap")
        expect(page.get_by_label("Review status")).to_have_value("open")
        browser.close()
    print(
        "Rekha live Knowledge Graph, exact citations, and Overview drill-down passed."
    )


if __name__ == "__main__":
    main()
