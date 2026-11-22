"""Verify the Rekha shell, responsive desks, and graph selection in mock mode."""

import argparse
import shutil
from pathlib import Path

from p05_workspace import ORDERING, close_citation, import_file, open_citation, search
from playwright.sync_api import expect, sync_playwright


def check_workbench(page, base, screenshots):
    page.goto(base)
    expect(page).to_have_title("Rekha | Change intelligence workbench")
    expect(page.get_by_text("രേഖ", exact=True)).to_be_visible()
    nav = page.get_by_role("navigation", name="Workbench desks")
    query = nav.get_by_role("button", name="Query", exact=True)
    sources = nav.get_by_role("button", name="Sources")
    impact = nav.get_by_role("button", name="Trace impact")
    findings = nav.get_by_role("button", name="Findings")
    expect(query).to_have_attribute("aria-current", "page")

    def capture(name):
        if screenshots:
            page.evaluate("document.fonts.ready")
            page.screenshot(
                path=str(screenshots / f"{name}.png"),
                full_page=not name.startswith("evidence-"),
                animations="disabled",
            )

    latest = import_file(page, ORDERING)
    expect(latest.get_by_role("status")).to_contain_text("Indexing sources")
    with page.expect_response(
        lambda response: (
            "/api/workspace/jobs/" in response.url
            and response.ok
            and response.json()["status"] == "succeeded"
        )
    ):
        query.click()
        expect(page.get_by_role("heading", name="Explore your sources")).to_be_visible()
        expect(latest).to_be_hidden()
    sources.click()
    expect(latest.get_by_role("status")).to_contain_text("Import complete")
    capture("sources-1440")

    results = search(page, "ordering checkout")
    citation = results.get_by_role("button", name="Open citation", exact=False).first
    capture("query-1440")
    dialog = open_citation(page, citation)
    capture("evidence-1440")
    close_citation(page, dialog, citation)

    impact.click()
    page.get_by_role("button", name="Analyze change").click()
    page.get_by_role("table").get_by_role("button", name="Ordering", exact=True).click()
    preview = page.get_by_role("complementary", name="Selected system evidence")
    expect(preview.locator("blockquote")).to_contain_text("legacy session token")
    capture("change-brief-1440")
    page.get_by_text("View dependency map", exact=True).click()
    graph = page.get_by_role("figure").filter(has_text="Dependency graph")
    node = graph.get_by_role("button", name="Indirect · Hop 2 Support Console")
    node.focus()
    page.keyboard.press("Enter")
    expect(node).to_have_attribute("aria-pressed", "true")
    matches = page.locator(".impact-path[data-highlighted=true]")
    expect(matches).to_have_count(1)
    expect(matches).to_contain_text("Indirect path to Support Console")
    expect(
        matches.get_by_role("button", name="Open dependency evidence").first
    ).to_be_visible()
    capture("impact-1440")

    findings.click()
    finding = page.get_by_role("article").first
    expect(finding).to_be_visible()
    page.get_by_text("Compare passages", exact=False).first.click()
    expect(page.locator(".finding-comparison")).to_be_visible()
    capture("findings-1440")

    for width in (768, 390):
        page.set_viewport_size({"width": width, "height": 844})
        for button, heading, name in (
            (query, "Explore your sources", "query"),
            (sources, "Sources", "sources"),
            (impact, "Trace change impact", "impact"),
            (findings, "Findings", "findings"),
        ):
            button.click()
            expect(
                page.get_by_role("heading", name=heading, exact=True)
            ).to_be_visible()
            expect(button).to_have_attribute("aria-current", "page")
            assert page.evaluate(
                "document.documentElement.scrollWidth === innerWidth"
            ), heading
            if name == "impact":
                page.get_by_role("button", name="Analyze change").click()
                expect(
                    page.get_by_role("heading", name="Dependency paths")
                ).to_be_visible()
                if width == 390:
                    expect(graph).to_be_hidden()
            capture(f"{name}-{width}")

    query.click()
    dialog = open_citation(page, citation)
    assert abs(dialog.bounding_box()["width"] - 390) <= 1
    capture("evidence-390")
    close_citation(page, dialog, citation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3129")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        check_workbench(page, args.base, args.screenshots)
        assert not errors, errors
        browser.close()
    print("Rekha mock workbench passed at 390, 768, and 1440px.")


if __name__ == "__main__":
    main()
