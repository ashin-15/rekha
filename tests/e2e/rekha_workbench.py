"""Verify the Rekha shell, responsive desks, and graph selection in mock mode."""

import argparse
import json
import shutil
from time import monotonic
from pathlib import Path

from p05_workspace import (
    EXAMPLES,
    ORDERING,
    close_citation,
    import_file,
    open_citation,
    search,
)
from playwright.sync_api import expect, sync_playwright


def check_workbench(page, base, screenshots):
    page.goto(base)
    expect(page).to_have_title("Rekha | Change intelligence workbench")
    expect(page.locator(".brand:visible").get_by_text("രേഖ", exact=True)).to_be_visible()
    nav = page.get_by_role("navigation", name="Workbench desks")
    query = nav.get_by_role("button", name="Ask Rekha", exact=True)
    sources = nav.get_by_role("button", name="Knowledge Hub")
    impact = nav.get_by_role("button", name="Impact Studio")
    findings = nav.get_by_role("button", name="Knowledge Health")
    expect(nav.get_by_role("button", name="Overview")).to_have_attribute(
        "aria-current", "page"
    )

    def capture(name):
        if screenshots:
            page.evaluate("document.fonts.ready")
            page.screenshot(
                path=str(screenshots / f"{name}.png"),
                full_page=not name.startswith("evidence-"),
                animations="disabled",
            )

    page.get_by_role("button", name="Open conflicts").click()
    expect(page.get_by_role("heading", name="Knowledge Health")).to_be_focused()
    expect(page.get_by_label("Finding type")).to_have_value("conflict")
    expect(page.get_by_label("Review status")).to_have_value("open")
    expect(page.get_by_role("article").first).to_be_visible()
    nav.get_by_role("button", name="Overview").click()

    page.get_by_role("button", name="Open ownership gaps").click()
    expect(page.get_by_label("Finding type")).to_have_value("ownership_gap")
    gap = page.get_by_role("article").filter(has_text="No active owner is documented")
    expect(gap).to_be_visible()
    gap.get_by_text("Inspect evidence", exact=False).click()
    gap_citation = gap.get_by_role("button", name="Open citation", exact=False)
    close_citation(page, open_citation(page, gap_citation), gap_citation)
    nav.get_by_role("button", name="Overview").click()

    collapse = nav.get_by_role("button", name="Collapse sidebar")
    collapse.click()
    expect(nav.get_by_role("button", name="Expand sidebar")).to_have_attribute(
        "aria-expanded", "false"
    )
    nav.get_by_role("button", name="Expand sidebar").click()
    page.get_by_role("banner").get_by_role("button", name="Global search").click()
    expect(page.get_by_label("Search terms")).to_be_focused()

    nav.get_by_role("button", name="Knowledge Graph").click()
    page.get_by_label("Find an entity").fill("Auth API")
    page.get_by_role("button", name="Find entities").click()
    page.get_by_role("button", name="Production Auth API", exact=True).click()
    relationships = page.get_by_role("region", name="Entity relationships")
    relationships.locator("summary").click()
    expect(
        relationships.get_by_role("listitem").filter(has_text="depends on").first
    ).to_be_visible()
    evidence = relationships.get_by_role(
        "button", name="Open relationship evidence"
    ).first
    close_citation(page, open_citation(page, evidence), evidence)
    relationships.get_by_role("button", name="Explore Invoicing", exact=True).click()
    expect(
        relationships.get_by_role("button", name="Explore Support Console")
    ).to_be_visible()
    expect(relationships.get_by_role("button", name="Explore Ordering")).to_have_count(
        1
    )
    expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible()
    capture("knowledge-graph-1440")

    sources.click()
    inventory = page.get_by_role("region", name="Documents")
    expect(
        inventory.get_by_role("row").filter(has_text="Ordering checkout runbook")
    ).to_contain_text("Indexed")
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
        expect(page.get_by_role("heading", name="Ask Rekha")).to_be_visible()
        expect(page.get_by_role("region", name="Answer and search status")).to_contain_text("This is a preview")
        expect(latest).to_be_hidden()
    sources.click()
    expect(latest.get_by_role("status")).to_contain_text("Import complete")
    capture("sources-1440")

    results = search(page, "ordering checkout")
    citation = results.get_by_role("button", name="Open citation", exact=False).first
    capture("query-1440")
    dialog = open_citation(page, citation)
    expect(dialog).to_have_attribute("data-docked", "true")
    expect(page.get_by_role("navigation", name="Workbench desks")).to_be_visible()
    assert not dialog.evaluate("(element) => element.matches(':modal')")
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
            (query, "Ask Rekha", "query"),
            (sources, "Knowledge Hub", "sources"),
            (impact, "Impact Studio", "impact"),
            (findings, "Knowledge Health", "findings"),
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
    expect(dialog).to_have_attribute("data-docked", "false")
    assert dialog.evaluate("(element) => element.matches(':modal')")
    assert abs(dialog.bounding_box()["width"] - 390) <= 1
    capture("evidence-390")
    close_citation(page, dialog, citation)


def check_desk_routes(page, base):
    routes = [
        ("/ask", "Ask Rekha"),
        ("/knowledge-graph", "Knowledge Graph"),
        ("/impact-studio", "Impact Studio"),
        ("/knowledge-health", "Knowledge Health"),
        ("/knowledge-hub", "Knowledge Hub"),
        ("/", "Overview"),
    ]
    page.goto(base + "/")
    nav = page.get_by_role("navigation", name="Workbench desks")
    for path, title in routes:
        nav.get_by_role("button", name=title, exact=True).click()
        expect(page).to_have_url(base + path)
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    page.go_back()
    expect(
        page.get_by_role("heading", name="Knowledge Hub", exact=True)
    ).to_be_visible()
    page.reload()
    expect(
        page.get_by_role("heading", name="Knowledge Hub", exact=True)
    ).to_be_visible()
    for path, title in routes[:-1]:
        page.goto(base + path)
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()


def check_desk_errors(page, base):
    for path, operation, button in (
        ("/", "workspace-summary", None),
        ("/ask", "search", "Search sources"),
        ("/knowledge-graph", "entities?*", None),
        ("/impact-studio", "impact-analyses", "Analyze change"),
        ("/knowledge-health", "issues?*", None),
        ("/knowledge-hub", "documents?*", None),
    ):
        pattern = f"**/api/workspace/{operation}"
        for status, message in (
            (403, "This action is unavailable to your session."),
            (503, "The API is temporarily unavailable. Try again."),
        ):
            page.route(pattern, lambda route: route.fulfill(status=status))
            page.goto(base + path)
            if path == "/ask":
                page.get_by_label("Search terms").fill("ordering")
            if path == "/knowledge-graph":
                page.get_by_label("Find an entity").fill("Auth API")
            if button:
                page.get_by_role("button", name=button, exact=True).click()
            expect(page.get_by_role("alert").filter(has_text=message)).to_be_visible()
            page.unroute(pattern)


def check_desk_loading_and_empty(page, base):
    impact = json.loads((EXAMPLES / "analyzeImpact-response-empty.json").read_text())
    summary = {
        "open_findings": {
            kind: 0
            for kind in ("conflict", "freshness", "edge_review", "ownership_gap")
        },
        "failed_ingestions": [],
    }
    empty_page = {"items": [], "next_cursor": None}
    for path, operation, button, pending, empty, response in (
        (
            "/",
            "workspace-summary",
            None,
            "Loading workspace summary…",
            "No recent indexing failures.",
            summary,
        ),
        (
            "/ask",
            "search",
            "Search sources",
            "Searching sources…",
            "No matching sources.",
            {"hits": []},
        ),
        (
            "/knowledge-graph",
            "entities?*",
            None,
            "Loading graph data…",
            "No entities are visible in this workspace.",
            empty_page,
        ),
        (
            "/impact-studio",
            "impact-analyses",
            "Analyze change",
            "Tracing dependent systems…",
            "No impact paths found.",
            impact,
        ),
        (
            "/knowledge-health",
            "issues?*",
            None,
            "Loading findings…",
            "No findings match these filters.",
            empty_page,
        ),
        (
            "/knowledge-hub",
            "documents?*",
            None,
            "Loading documents…",
            "No documents are visible in this workspace.",
            empty_page,
        ),
    ):
        pattern = f"**/api/workspace/{operation}"
        held = []
        page.route(pattern, lambda route: held.append(route))
        page.goto(base + path)
        if path == "/ask":
            page.get_by_label("Search terms").fill("ordering")
        if path == "/knowledge-graph":
            page.get_by_label("Find an entity").fill("Auth API")
        if button:
            page.get_by_role("button", name=button, exact=True).click()
        expect(page.get_by_text(pending, exact=True)).to_be_visible()
        deadline = monotonic() + 5
        while not held and monotonic() < deadline:
            page.wait_for_timeout(20)
        assert len(held) == 1
        held[0].fulfill(json=response)
        expect(page.get_by_text(empty, exact=False)).to_be_visible()
        page.unroute(pattern)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3129")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        for theme in ("dark", "light"):
            page = browser.new_page(viewport={"width": 1440, "height": 960})
            page.add_init_script(f"localStorage.setItem('rekha-theme', '{theme}')")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            screenshots = args.screenshots / theme if args.screenshots else None
            if screenshots:
                screenshots.mkdir(parents=True, exist_ok=True)
            check_workbench(page, args.base, screenshots)
            check_desk_routes(page, args.base.rstrip("/"))
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            assert not errors, errors
            page.close()
        page = browser.new_page()
        check_desk_errors(page, args.base.rstrip("/"))
        check_desk_loading_and_empty(page, args.base.rstrip("/"))
        browser.close()
    print("Rekha mock workbench passed in both themes at 390, 768, and 1440px.")


if __name__ == "__main__":
    main()
