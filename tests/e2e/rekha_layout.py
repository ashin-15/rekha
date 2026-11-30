"""Verify the sequential UI layout tasks against a production mock workspace."""

import argparse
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
                page.screenshot(path=str(args.screenshots / f"ui-{args.task:02}-{theme}-{width}.png"), full_page=True)
                assert not errors, errors
                page.close()
        browser.close()
    print(f"UI-{args.task:02} layout passed in both themes at 390, 768, 1024, and 1440px.")


if __name__ == "__main__":
    main()
