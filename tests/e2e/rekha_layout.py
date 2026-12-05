"""Verify the sequential UI layout tasks against a production mock workspace."""

import argparse
import json
from pathlib import Path
import shutil
from time import monotonic
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Error, expect, sync_playwright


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


def check_search_layout(page, base, width):
    page.goto(base + "/ask")
    controls = page.get_by_role("group", name="Highlight matches")
    expect(controls).to_have_count(0)
    expect(page.get_by_text("Enter a term to find matching passages.")).to_be_visible()
    requests = []
    held = []

    def hold_search(route):
        requests.append(route.request.post_data_json)
        held.append(route)

    page.route("**/api/workspace/search", hold_search)
    page.get_by_label("Search terms").fill("ordering checkout")
    page.get_by_role("button", name="Search sources", exact=True).click()
    expect(page.get_by_text("Searching sources…", exact=True)).to_be_visible()
    expect(controls).to_have_count(0)
    deadline = monotonic() + 5
    while not held and monotonic() < deadline:
        page.wait_for_timeout(20)
    assert len(held) == 1
    examples = Path(__file__).resolve().parents[2] / "packages/contracts/examples/0.1.0"
    response = json.loads((examples / "searchSources-response-ok.json").read_text())
    held.pop().fulfill(json=response)
    expect(controls).to_be_visible()
    expect(controls.get_by_label("Each word")).to_be_checked()
    title = page.get_by_role("heading", name="Search results", exact=True).bounding_box()
    options = controls.bounding_box()
    if width >= 640:
        assert options["x"] > title["x"] + title["width"]
        assert abs(options["y"] - title["y"]) < 24
    else:
        assert options["y"] >= title["y"] + title["height"]
    controls.get_by_label("Each word").focus()
    page.keyboard.press("ArrowRight")
    expect(controls.get_by_label("Exact phrase")).to_be_checked()
    assert len(requests) == 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.unroute("**/api/workspace/search", hold_search)


def check_search_states(page, base):
    page.goto(base + "/ask")
    controls = page.get_by_role("group", name="Highlight matches")
    page.route("**/api/workspace/search", lambda route: route.fulfill(json={"hits": []}))
    page.get_by_label("Search terms").fill("no matching sources")
    page.get_by_role("button", name="Search sources", exact=True).click()
    expect(page.get_by_text("No matching sources.", exact=False)).to_be_visible()
    expect(controls).to_be_visible()
    page.unroute("**/api/workspace/search")
    page.route("**/api/workspace/search", lambda route: route.fulfill(status=503, json={"error": "unavailable"}))
    page.get_by_role("button", name="Search sources", exact=True).click()
    expect(page.get_by_role("region", name="Search results").get_by_role("alert")).to_be_visible()
    expect(controls).to_have_count(0)
    page.get_by_role("tab", name="Ask a question", exact=True).click()
    expect(controls).to_have_count(0)
    expect(page.get_by_label("Your question")).to_be_visible()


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



def check_graph_layout(page, base, width):
    from p05_workspace import close_citation, open_citation

    requests = []
    page.on("request", lambda request: requests.append(request.url) if "/api/workspace/entities" in request.url else None)
    page.goto(base + "/knowledge-graph")
    choices = page.get_by_role("list", name="Starter entities")
    expect(choices.get_by_role("button")).to_have_count(4)
    starter = [url for url in requests if "/entities?" in url]
    assert len(starter) == 1, starter
    assert parse_qs(urlparse(starter[0]).query) == {"limit": ["4"]}
    expect(page.locator(".knowledge-canvas")).to_have_count(0)
    choices.get_by_role("button").first.focus()
    page.keyboard.press("Enter")
    canvas = page.locator(".knowledge-canvas .react-flow")
    expect(canvas).to_be_visible()
    expect(canvas.locator(".react-flow__node")).not_to_have_count(0)
    panel = page.locator(".graph-panel").bounding_box()
    assert abs(panel["y"] + panel["height"] - (page.viewport_size["height"] - 20)) < 3, panel
    search = page.locator(".graph-search").bounding_box()
    stage = page.locator(".graph-stage").bounding_box()
    assert search["x"] >= stage["x"] and search["y"] >= stage["y"]
    assert search["x"] + search["width"] <= stage["x"] + stage["width"]
    relationships = page.get_by_role("region", name="Entity relationships")
    details = relationships.locator("details")
    expect(details).not_to_have_attribute("open", "")
    relationships.locator("summary").focus()
    page.keyboard.press("Enter")
    evidence = relationships.get_by_role("button", name="Open relationship evidence").first
    close_citation(page, open_citation(page, evidence), evidence)
    count = len(requests)
    page.get_by_label("Relationship", exact=True).select_option("depends_on")
    page.get_by_label("Environment", exact=True).select_option("production")
    assert len(requests) == count
    expect(relationships.get_by_role("listitem").first).to_be_visible()
    page.get_by_label("Relationship", exact=True).select_option("")
    page.get_by_label("Environment", exact=True).select_option("")
    relationships.locator("summary").click()
    if width >= 1024:
        page.get_by_role("button", name="Collapse sidebar").click()
        expect(canvas).to_be_visible()
        page.get_by_role("button", name="Expand sidebar").click()
    page.set_viewport_size({"width": width, "height": 800})
    expect(canvas).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": width, "height": 960})


def check_graph_states(page, base):
    entities_pattern = "**/api/workspace/entities?*"
    graph_pattern = "**/api/workspace/entities/*/graph?depth=1"
    page.route(entities_pattern, lambda route: route.fulfill(status=503, json={}))
    page.goto(base + "/knowledge-graph")
    expect(page.locator(".knowledge-graph").get_by_role("alert")).to_contain_text("temporarily unavailable")
    page.unroute(entities_pattern)
    page.route(entities_pattern, lambda route: route.fulfill(json={"items": [], "next_cursor": None}))
    page.get_by_role("button", name="Retry graph data").click()
    expect(page.get_by_text("No entities are visible in this workspace.", exact=False)).to_be_visible()
    page.get_by_label("Find an entity").fill("unknown")
    page.get_by_role("button", name="Find entities", exact=True).click()
    expect(page.get_by_text("No matching entities.", exact=True)).to_be_visible()
    page.unroute(entities_pattern)
    page.reload()
    choices = page.get_by_role("list", name="Starter entities")
    expect(choices.get_by_role("button")).to_have_count(4)
    page.route(graph_pattern, lambda route: route.fulfill(status=503, json={}))
    choices.get_by_role("button").first.click()
    expect(page.locator(".knowledge-graph").get_by_role("alert")).to_be_visible()
    page.unroute(graph_pattern)
    page.get_by_role("button", name="Retry graph data").click()
    expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible()
    # A root revoked between expansions must clear the entire old graph.
    root = page.locator(".react-flow__node.graph-root").get_attribute("data-id")
    page.route(f"**/api/workspace/entities/{root}/graph?depth=1", lambda route: route.fulfill(status=404, json={}))
    page.get_by_role("region", name="Entity relationships").locator("summary").click()
    page.get_by_role("button", name="Explore Invoicing", exact=True).click()
    expect(page.locator(".knowledge-graph").get_by_role("alert")).to_contain_text("unavailable")
    expect(page.locator(".knowledge-canvas")).to_have_count(0)
    page.unroute_all(behavior="ignoreErrors")
    # Starting another search cancels the initial starter load; a late result
    # cannot replace the final query's empty result.
    held = []
    page.route(entities_pattern, lambda route: held.append(route) if "query=" not in route.request.url else route.fulfill(json={"items": [], "next_cursor": None}))
    page.reload()
    expect(page.get_by_role("status").filter(has_text="Loading graph data")).to_be_visible()
    page.get_by_label("Find an entity").fill("unknown")
    page.get_by_role("button", name="Find entities", exact=True).click()
    expect(page.get_by_text("No matching entities.", exact=True)).to_be_visible()
    assert held
    for route in held:
        try:
            route.fulfill(json={"items": [{"id": "late", "name": "Late private entity", "aliases": []}], "next_cursor": None})
        except Error:
            pass  # The browser may already have cancelled the intercepted request.
    expect(page.get_by_role("button", name="Late private entity", exact=True)).to_have_count(0)
    # Unmount while a search is pending and return to a fresh graph instance.
    page.unroute_all(behavior="ignoreErrors")
    held = []
    page.route(entities_pattern, lambda route: held.append(route))
    page.get_by_role("button", name="Find entities", exact=True).click()
    expect(page.get_by_role("status").filter(has_text="Loading graph data")).to_be_visible()
    page.get_by_role("button", name="Overview", exact=True).click()
    page.unroute_all(behavior="ignoreErrors")
    page.get_by_role("button", name="Knowledge Graph", exact=True).click()
    expect(page.get_by_role("list", name="Starter entities").get_by_role("button")).to_have_count(4)



def check_graph_expansion_limit(page, base):
    examples = Path(__file__).resolve().parents[2] / "packages/contracts/examples/0.1.0"
    graph = json.loads((examples / "getEntityGraph-response-ok.json").read_text())
    template = graph["entities"][0]
    edge_template = graph["edges"][0]
    entities = [{**template, "id": f"node-{i}", "name": f"Synthetic system {i}"} for i in range(10)]
    edges = [{**edge_template, "id": f"edge-{i}", "from_entity_id": "node-0", "to_entity_id": f"node-{i}"} for i in range(1, 10)]
    page.route("**/api/workspace/entities?*", lambda route: route.fulfill(json={"items": entities[:1], "next_cursor": None}))
    requests = []

    def neighborhood(route):
        root = route.request.url.split("/entities/")[1].split("/")[0]
        requests.append(root)
        route.fulfill(json={**graph, "root_entity_id": root, "entities": entities, "edges": edges})

    page.route("**/api/workspace/entities/*/graph?depth=1", neighborhood)
    page.goto(base + "/knowledge-graph")
    page.get_by_role("button", name="Synthetic system 0", exact=True).click()
    details = page.get_by_role("region", name="Entity relationships")
    details.locator("summary").click()
    for i in range(1, 8):
        details.get_by_role("button", name=f"Explore Synthetic system {i}", exact=True).click()
        expect(page.get_by_role("status").filter(has_text="Loading graph data")).to_have_count(0)
    assert len(requests) == sum(range(1, 9)), requests
    count = len(requests)
    details.get_by_role("button", name="Explore Synthetic system 8", exact=True).click()
    expect(page.locator(".knowledge-graph").get_by_role("alert")).to_contain_text("up to 8 expanded neighborhoods")
    assert len(requests) == count
    expect(page.locator(".knowledge-canvas .react-flow")).to_be_visible()


def check_impact_layout(page, base):
    page.goto(base + "/impact-studio")
    controls = page.locator(".impact-controls")
    results = page.locator(".brief-result-area")
    container = page.locator(".impact-workspace-container")
    expect(page.get_by_text("Explore a proposed change")).to_be_visible()
    left, right = controls.bounding_box(), results.bounding_box()
    if container.bounding_box()["width"] >= 960:
        assert abs(left["width"] - 380) < 1
        assert right["x"] > left["x"] + left["width"]
    else:
        assert right["y"] >= left["y"] + left["height"]
    change = page.get_by_label("Proposed change")
    change.fill("A synthetic change")
    page.get_by_role("button", name="Analyze change").click()
    expect(page.get_by_role("heading", name="A synthetic change")).to_be_focused()
    expect(change).to_have_value("A synthetic change")
    expect(controls).to_be_visible()
    page.get_by_role("button", name="Edit change").click()
    expect(page.get_by_label("Find a system or entity")).to_be_focused()
    change.fill("A revised synthetic change")
    page.get_by_role("button", name="Analyze change").click()
    expect(page.get_by_role("heading", name="A revised synthetic change")).to_be_focused()
    expect(change).to_have_value("A revised synthetic change")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_findings_layout(page, base):
    page.goto(base + "/knowledge-health")
    section = page.get_by_role("region", name="Documentation findings")
    expect(section.get_by_role("button", name="Apply filters")).to_have_count(0)
    expect(section.get_by_label("Finding type")).to_be_enabled()
    expect(section.get_by_label("Review status")).to_be_enabled()
    kind = section.get_by_label("Finding type").bounding_box()
    status = section.get_by_label("Review status").bounding_box()
    if page.viewport_size["width"] >= 768:
        assert abs(kind["y"] - status["y"]) < 2
    section.get_by_label("Finding type").select_option("conflict")
    expect(section.get_by_role("status").first).to_contain_text("finding")
    section.get_by_label("Review status").select_option("open")
    expect(section.get_by_label("Finding type")).to_have_value("conflict")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_findings_race(page, base):
    held = []
    page.route("**/api/workspace/issues?*", lambda route: held.append(route))
    page.goto(base + "/knowledge-health")
    section = page.get_by_role("region", name="Documentation findings")
    expect(section.get_by_text("Loading findings…")).to_be_visible()
    section.get_by_label("Finding type").select_option("conflict")
    section.get_by_label("Review status").select_option("accepted")
    deadline = monotonic() + 5
    while len(held) < 3 and monotonic() < deadline:
        page.wait_for_timeout(20)
    assert len(held) >= 3
    assert "kind=conflict" in held[-1].request.url and "status=accepted" in held[-1].request.url
    held[-1].fulfill(json={"items": [], "next_cursor": None})
    expect(section.get_by_text("No findings match these filters.")).to_be_visible()
    assert section.get_by_label("Review status").input_value() == "accepted"
    for route in held[:-1]:
        try:
            route.fulfill(json=json.loads((Path(__file__).resolve().parents[2] / "packages/contracts/examples/0.1.0/listIssues-response-ok.json").read_text()))
        except Exception:
            pass  # Superseded requests may already be aborted by the browser.
    expect(section.get_by_role("article")).to_have_count(0)
    page.unroute("**/api/workspace/issues?*")
    page.route("**/api/workspace/issues?*", lambda route: route.fulfill(status=503, json={}), times=1)
    section.get_by_label("Review status").select_option("open")
    expect(section.get_by_role("alert")).to_be_visible()
    expect(section.get_by_role("button", name="Retry findings")).to_be_visible()
    with page.expect_response("**/api/workspace/issues?*") as response:
        section.get_by_role("button", name="Retry findings").click()
    assert response.value.ok
    expect(section.get_by_role("alert")).to_have_count(0)
    expect(section.get_by_text("Loading findings…")).to_have_count(0)


def check_hub_layout(page, base):
    page.goto(base + "/knowledge-hub")
    inventory = page.get_by_role("region", name="Documents")
    indexing = page.get_by_role("region", name="Indexing status")
    expect(inventory).to_be_visible()
    expect(indexing).to_be_visible()
    expect(inventory.get_by_role("heading", name="Indexing status")).to_have_count(0)
    assert indexing.bounding_box()["y"] >= inventory.bounding_box()["y"] + inventory.bounding_box()["height"]
    assert abs(indexing.bounding_box()["width"] - inventory.bounding_box()["width"]) < 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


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
                page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
                page.add_init_script(f"localStorage.setItem('rekha-theme', '{theme}')")
                check_shell(page, args.base, width)
                if args.task >= 2:
                    check_headers(page, args.base)
                if args.task >= 3:
                    check_overview(page, args.base, width)
                if args.task >= 4:
                    check_search_layout(page, args.base, width)
                if args.task >= 5:
                    check_graph_layout(page, args.base, width)
                if args.task >= 6:
                    check_impact_layout(page, args.base)
                if args.task >= 7:
                    check_findings_layout(page, args.base)
                if args.task >= 8:
                    check_hub_layout(page, args.base)
                page.screenshot(path=str(args.screenshots / f"ui-{args.task:02}-{theme}-{width}.png"), full_page=True)
                assert not errors, errors
                page.close()
        if args.task >= 3:
            page = browser.new_page()
            check_indexing_failure(page, args.base)
            page.close()
        if args.task >= 4:
            page = browser.new_page()
            check_search_states(page, args.base)
            page.close()
        if args.task >= 5:
            page = browser.new_page()
            check_graph_states(page, args.base)
            page.close()
            page = browser.new_page()
            check_graph_expansion_limit(page, args.base)
            page.close()
        if args.task >= 7:
            page = browser.new_page()
            check_findings_race(page, args.base)
            page.close()
        browser.close()
    print(f"UI-{args.task:02} layout passed in both themes at 390, 768, 1024, and 1440px.")


if __name__ == "__main__":
    main()
