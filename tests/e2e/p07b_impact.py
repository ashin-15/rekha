"""Browser acceptance checks for impact analysis in mock and live workspaces."""

import argparse
import os
import shutil
from pathlib import Path

from p05_workspace import (
    EXAMPLES,
    P02,
    close_citation,
    connect,
    json_file,
    open_citation,
)
from playwright.sync_api import expect, sync_playwright

IMPACT = "**/api/workspace/impact-analyses"
ENTITIES = "**/api/workspace/entities?*"
EVIDENCE = "**/api/workspace/evidence/"
CHANGE = "Analyze change"


def submit(page, request=None):
    if request is not None:
        page.get_by_label("Proposed change").fill(request["change"])
        page.get_by_label("Environment", exact=True).select_option(
            request["environment"]
        )
        page.get_by_label("Effective time (UTC)").fill(
            request["as_of"].removesuffix("Z")
        )
        page.get_by_label("Maximum hops").select_option(str(request["max_depth"]))
    with page.expect_response(IMPACT) as response:
        page.get_by_role("button", name=CHANGE).click()
    assert response.value.ok, f"Impact request returned HTTP {response.value.status}"
    return response.value.json()


def lookup(page, query):
    page.get_by_label("Find a system or entity").fill(query)
    with page.expect_response(ENTITIES) as response:
        page.get_by_role("button", name="Find entities").click()
    assert response.value.ok, f"Entity lookup returned HTTP {response.value.status}"
    return response.value.json()["items"]


def check_citation(page, button, evidence_id):
    with page.expect_response(EVIDENCE + evidence_id) as response:
        dialog = open_citation(page, button)
    evidence = response.value.json()
    assert evidence["id"] == evidence_id
    expect(
        dialog.get_by_text(evidence["source"]["version_id"], exact=True)
    ).to_be_visible()
    expect(dialog.locator("blockquote")).to_have_text(evidence["quote"])
    close_citation(page, dialog, button)


def check_paths(page, results, analysis):
    names = {entity["id"]: entity["name"] for entity in analysis["entities"]}
    edges = {edge["id"]: edge for edge in analysis["edges"]}
    paths = results.locator(".impact-path")
    expect(paths).to_have_count(len(analysis["paths"]))
    opened = 0
    for path_index, path in enumerate(analysis["paths"]):
        path_row = paths.nth(path_index)
        entities = path["entity_ids"]
        edge_ids = path["edge_ids"]
        kind = "Direct" if len(edge_ids) == 1 else "Indirect"
        expect(path_row.get_by_role("heading")).to_have_text(
            f"{kind} path to {names[entities[-1]]}"
        )
        expect(path_row.locator(".impact-root")).to_contain_text(names[entities[0]])
        hops = path_row.locator(".impact-hops > li")
        expect(hops).to_have_count(len(edge_ids))
        for index, edge_id in enumerate(edge_ids):
            edge = edges[edge_id]
            current, dependent = entities[index : index + 2]
            assert (edge["relation"], edge["from_entity_id"], edge["to_entity_id"]) == (
                "depends_on",
                dependent,
                current,
            )
            hop = hops.nth(index)
            expect(hop).to_contain_text(
                f"{names[dependent]} depends on {names[current]}"
            )
            citations = hop.get_by_role("button", name="Open dependency evidence")
            expect(citations).to_have_count(len(edge["evidence_ids"]))
            assert edge["evidence_ids"], f"Missing evidence on {edge_id}"
            for citation_index, evidence_id in enumerate(edge["evidence_ids"]):
                check_citation(page, citations.nth(citation_index), evidence_id)
                opened += 1
    return opened


def check_unavailable_citation(page, button, status):
    page.route(
        EVIDENCE + "ev_support_dependency",
        lambda route: route.fulfill(
            status=status,
            json={"id": "unexpected_id", "message": "Hidden source title"},
        ),
        times=1,
    )
    button.click()
    dialog = page.get_by_role("dialog", name="Source citation")
    expect(dialog.get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )
    expect(dialog.get_by_text("Hidden source title")).to_have_count(0)
    close_citation(page, dialog, button)


def check_mock(page, results, screenshot):
    expect(page.get_by_text("Mock workspace", exact=True)).to_be_visible()
    pending = []
    page.route(IMPACT, lambda route: pending.append(route), times=1)
    with page.expect_response(IMPACT) as response:
        page.get_by_role("button", name=CHANGE).click()
        expect(results.get_by_role("status")).to_contain_text(
            "Tracing dependent systems"
        )
        assert pending
        pending[0].continue_()
    data = response.value.json()
    expected = json_file(EXAMPLES / "analyzeImpact-response-ok.json")
    assert data["paths"] == expected["paths"]
    assert check_paths(page, results, data) == 3
    expect(results.get_by_text("Billing Support", exact=False)).to_be_visible()
    check_citation(
        page,
        results.locator(".impact-hops > li").last.get_by_role(
            "button", name="Open owner evidence"
        ),
        "ev_support_owner",
    )

    button = results.get_by_role("button", name="Open dependency evidence").last
    check_unavailable_citation(page, button, 200)
    check_unavailable_citation(page, button, 404)

    invalid_edge = {**data["edges"][-1], "evidence_ids": []}
    page.route(
        IMPACT,
        lambda route: route.fulfill(
            json={**data, "edges": [*data["edges"][:-1], invalid_edge]}
        ),
        times=1,
    )
    submit(page)
    expect(results.get_by_text("Evidence unavailable")).to_be_visible()

    page.get_by_label("Maximum hops").select_option("1")
    shallow = submit(page)
    assert shallow["limits"]["cutoff_reasons"] == ["depth"]
    expect(results.get_by_text("Traversal stopped early", exact=False)).to_contain_text(
        "hop limit"
    )
    expect(
        results.get_by_role("heading", name="Indirect path to Support Console")
    ).to_have_count(0)

    page.get_by_label("Effective time (UTC)").fill("2026-11-19T10:00")
    assert not submit(page)["paths"]
    expect(results.get_by_text("No impact paths found.", exact=True)).to_be_visible()

    assert not lookup(page, "unrepresented-entity")
    expect(page.get_by_text("No matching entities.", exact=True)).to_be_visible()
    assert lookup(page, "Auth API")[0]["id"] == "ent_prod_auth"
    page.get_by_label("Changed entity", exact=True).select_option("ent_prod_auth")
    page.get_by_label("Environment", exact=True).select_option("sandbox")
    with page.expect_response(IMPACT) as response:
        page.get_by_role("button", name=CHANGE).click()
    assert response.value.status == 404
    expect(results.get_by_role("alert")).to_have_text(
        "The requested item is unavailable."
    )

    page.set_viewport_size({"width": 320, "height": 844})
    submit(page, json_file(EXAMPLES / "analyzeImpact-request-ok.json"))
    expect(
        results.get_by_role("heading", name="Indirect path to Support Console")
    ).to_be_visible()
    assert page.locator("body").evaluate(
        "(body) => body.scrollWidth === window.innerWidth"
    )
    if screenshot:
        page.screenshot(path=str(screenshot), full_page=True)
    print(
        "P07b mock passed: path direction, exact evidence, owner evidence, cutoff, empty, failures, and mobile."
    )


def entity_key(entity):
    scope = entity["environment"]
    name = entity["name"].casefold().removeprefix(f"{scope} ")
    return (name, scope, entity["kind"])


def check_live(page, results):
    checks = json_file(P02 / "checks.json")["graph"]["happy_path_case_ids"]
    cases = {
        case["id"]: case
        for case in json_file(P02 / "gold" / "development.json")["cases"]
    }
    gold = json_file(P02 / "manifest.json")["entities"]
    opened = 0
    for case_id in checks:
        case = cases[case_id]
        request, expected = case["request"], case["expected"]
        gold_root = gold[request["root_entity_id"]]
        matches = [
            entity
            for entity in lookup(page, entity_key(gold_root)[0])
            if entity_key(entity) == entity_key(gold_root)
        ]
        assert len(matches) == 1, f"{case_id}: expected a unique visible root"
        root_id = matches[0]["id"]
        page.get_by_label("Changed entity", exact=True).select_option(root_id)
        analysis = submit(page, request)
        assert analysis["root_entity_id"] == root_id, case_id
        assert analysis["environment"] == request["environment"], case_id
        live = {entity["id"]: entity_key(entity) for entity in analysis["entities"]}
        paths = [
            [live[entity_id] for entity_id in path["entity_ids"]]
            for path in analysis["paths"]
        ]
        required = [
            [entity_key(gold[entity_id]) for entity_id in path]
            for path in expected["required_paths"]
        ]
        assert all(path in paths for path in required), (case_id, required, paths)
        reachable = {entity for path in paths for entity in path[1:]}
        assert reachable == {
            entity_key(gold[entity_id])
            for entity_id in expected["reachable_entity_ids"]
        }, case_id
        assert analysis["limits"]["cutoff_reasons"] == expected["cutoff_reasons"], (
            case_id
        )
        opened += check_paths(page, results, analysis)
    print(
        f"P07b live passed: {len(checks)} development cases and {opened} hop citations."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", default="http://127.0.0.1:3107")
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            page = browser.new_page(viewport={"width": 1360, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(args.base, wait_until="networkidle")
            if args.mode == "live":
                connect(page, os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"])
            page.get_by_role("button", name="Trace impact").click()
            results = page.get_by_role("region", name="Possible impact")
            if args.mode == "mock":
                check_mock(page, results, args.screenshot)
            else:
                check_live(page, results)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
