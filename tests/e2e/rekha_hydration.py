"""Verify clean hydration before and after an isolated verification build."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from playwright.sync_api import expect, sync_playwright


def check_desks(browser, base):
    for theme in ("light", "dark"):
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.add_init_script(f"localStorage.setItem('rekha-theme', '{theme}')")
        for path in ("/", "/ask", "/knowledge-graph", "/impact-studio", "/knowledge-health", "/knowledge-hub"):
            page.goto(base + path)
            expect(page.locator(".workspace-frame")).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            # Exercise hydration through a client-only theme interaction.
            toggle = page.get_by_role("switch", name="Dark mode")
            toggle.click()
            expect(toggle).to_have_attribute("aria-checked", "true" if theme == "light" else "false")
            toggle.click()
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            if path == "/knowledge-graph":
                choices = page.get_by_role("list", name="Starter entities").get_by_role("button")
                expect(choices.first).to_be_visible()
                choices.first.click()
                expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible()
                page.reload()
                expect(page.get_by_label("Find an entity")).to_be_visible()
            if path == "/ask":
                expect(page.locator(".results-title")).to_be_visible()
                expect(page.get_by_role("group", name="Highlight matches")).to_have_count(0)
                page.get_by_label("Search terms").fill("ordering checkout")
                page.get_by_role("button", name="Search sources", exact=True).click()
                expect(page.get_by_role("group", name="Highlight matches")).to_be_visible()
                page.reload()
                expect(page.locator(".results-title")).to_be_visible()
        assert not errors, errors
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3108")
    parser.add_argument("--build-during-run", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        check_desks(browser, args.base)
        print("All six desks hydrated without browser errors in both themes.", flush=True)
        if args.build_during_run:
            subprocess.run(["npm", "--prefix", "apps/web", "run", "build:verify"], check=True,
                           cwd=Path(__file__).resolve().parents[2])
            check_desks(browser, args.base)
            print("Development hydration remained clean after the isolated production build.", flush=True)
        browser.close()
    subprocess.run([sys.executable, str(Path(__file__).with_name("rekha_theme.py")), "--base", args.base], check=True)


if __name__ == "__main__":
    main()
