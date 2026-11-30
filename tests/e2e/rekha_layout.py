"""Verify the sequential UI layout tasks against a production mock workspace."""

import argparse
import json
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright


def check_shell(page, base, width):
    page.goto(base)
    nav = page.get_by_role("navigation", name="Workbench desks")
    expect(nav).to_be_visible()
    expect(page.get_by_role("button", name="Open conflicts")).to_be_visible()
    if width >= 1024:
        assert nav.bounding_box()["y"] == 0
        brand = nav.locator(".brand")
        expect(brand).to_be_visible()
        masthead = page.get_by_role("banner")
        assert masthead.bounding_box()["x"] >= nav.bounding_box()["width"]
        nav.get_by_role("button", name="Collapse sidebar").click()
        expect(nav.get_by_role("button", name="Expand sidebar")).to_be_visible()
        expect(brand.locator(".brand-mark")).to_be_visible()
        assert nav.bounding_box()["width"] == 64
        nav.get_by_role("button", name="Expand sidebar").click()
    else:
        expect(nav.locator(".sidebar-header")).to_be_hidden()
        assert nav.bounding_box()["y"] >= page.get_by_role("banner").bounding_box()["height"]
    page.get_by_role("button", name="Global search").click()
    expect(page.get_by_label("Search terms")).to_be_focused()
    page.go_back()
    expect(nav.get_by_role("button", name="Overview", exact=True)).to_have_attribute("aria-current", "page")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


def check_headers(page, base):
    for path in ("/", "/ask", "/knowledge-graph", "/impact-studio", "/knowledge-health", "/knowledge-hub"):
        page.goto(base + path)
        heading = page.locator(".desk-header h1")
        expect(heading).to_be_visible()
        expect(page.locator(".desk-heading p")).not_to_be_empty()
        content = page.locator(".desk-content")
        shell = page.locator("main.shell")
        box, outer = content.bounding_box(), shell.bounding_box()
        assert abs((box["x"] - outer["x"]) - (outer["x"] + outer["width"] - box["x"] - box["width"])) < 2
        if path not in ("/knowledge-graph", "/impact-studio"):
            assert box["width"] <= 1280
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
    expect(page.get_by_role("button", name="Import Source", exact=True)).to_be_visible()


def check_overview(page, base, width):
    page.goto(base)
    cards = page.locator(".overview-metrics button")
    expect(cards).to_have_count(4)
    columns = 4 if width >= 1024 else 2 if width >= 640 else 1
    positions = [round(cards.nth(i).bounding_box()["x"]) for i in range(4)]
    assert len(set(positions)) == columns
    assert cards.first.locator("strong").evaluate("el => getComputedStyle(el).fontSize") == "28px"
    expect(page.get_by_role("heading", name="Quick actions", exact=True)).to_be_visible()
    expect(page.get_by_text("No recent indexing failures.", exact=True)).to_be_visible()
    for label in ("Ask a question", "Explore graph", "Trace a change", "Review findings", "Import documents"):
        expect(page.locator(".overview-actions").get_by_role("button", name=label, exact=True)).to_be_visible()
    cards.first.click()
    expect(page.get_by_label("Finding type")).to_have_value("conflict")
    expect(page.get_by_label("Review status")).to_have_value("open")
    page.go_back()


def check_indexing_failure(page, base):
    examples = Path(__file__).resolve().parents[2] / "packages/contracts/examples/0.1.0"
    summary = json.loads((examples / "getWorkspaceSummary-response-ok.json").read_text())
    job = json.loads((examples / "getJob-response-partial.json").read_text())
    summary["failed_ingestions"] = [{"id": job["id"], "failed_items": 1, "updated_at": job["updated_at"]}]
    page.route("**/api/workspace/workspace-summary", lambda route: route.fulfill(json=summary))
    page.route("**/api/workspace/jobs/" + job["id"], lambda route: route.fulfill(json=job))
    page.goto(base)
    section = page.get_by_role("region", name="Recent indexing failures")
    section.locator("summary").click()
    expect(section).to_contain_text("Source 2: Duplicate source key")
    expect(section.get_by_text("No recent indexing failures.")).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3106")
    parser.add_argument("--task", type=int, default=1)
    parser.add_argument("--screenshots", type=Path, default=Path("/tmp/rekha-layout"))
    args = parser.parse_args()
    args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        for theme in ("light", "dark"):
            for width in (390, 768, 1024, 1440):
                page = browser.new_page(viewport={"width": width, "height": 960})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.add_init_script(f"localStorage.setItem('rekha-theme', '{theme}')")
                check_shell(page, args.base, width)
                if args.task >= 2:
                    check_headers(page, args.base)
                if args.task >= 3:
                    check_overview(page, args.base, width)
                page.screenshot(path=str(args.screenshots / f"ui-{args.task:02}-{theme}-{width}.png"), full_page=True)
                assert not errors, errors
                page.close()
        if args.task >= 3:
            page = browser.new_page()
            check_indexing_failure(page, args.base)
            page.close()
        browser.close()
    print(f"UI-{args.task:02} layout passed in both themes at 390, 768, 1024, and 1440px.")


if __name__ == "__main__":
    main()
