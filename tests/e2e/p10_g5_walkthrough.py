"""Run the synthetic presenter walkthrough in one live browser session."""

import argparse
import os
import shutil
from time import perf_counter

from p05_workspace import (
    ORDERING,
    P02,
    close_citation,
    connect,
    import_file,
    json_file,
    open_citation,
    question,
)
from p07b_impact import check_paths, entity_key, lookup, submit
from p08b_findings import all_findings, compare, enter, finding, submit_review
from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3000")
    args = parser.parse_args()
    engineering = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
    support = os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"]
    cases = {
        case["id"]: case for case in json_file(P02 / "gold/development.json")["cases"]
    }
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1360, "height": 900})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        start = perf_counter()
        page.goto(args.base, wait_until="networkidle")
        expect(page.get_by_text("Live API", exact=True)).to_be_visible()
        connect(page, engineering)

        latest = import_file(page, ORDERING, key="ordering")
        expect(latest.get_by_role("status")).to_contain_text("1 of 1 sources ready")
        answer = question(page, cases["P02-D02"]["request"]["question"])
        citation = answer.get_by_role("button", name="Open citation", exact=False).first
        close_citation(page, open_citation(page, citation), citation)
        print("Intake and answer citation passed", flush=True)

        page.get_by_role("button", name="Impact Studio").click()
        results = page.get_by_role("region", name="Possible impact")
        [root] = [
            entity
            for entity in lookup(page, "auth api")
            if entity_key(entity) == ("auth api", "production", "system")
        ]
        page.get_by_label("Changed entity", exact=True).select_option(root["id"])
        analysis = submit(page, cases["P02-I01"]["request"])
        expect(
            results.get_by_role("heading", name="Direct path to Production Ordering")
        ).to_be_visible()
        expect(
            results.get_by_role(
                "heading", name="Indirect path to Production Support Console"
            )
        ).to_be_visible()
        assert check_paths(page, results, analysis) >= 3
        owner = results.get_by_role("button", name="Open owner evidence").first
        close_citation(page, open_citation(page, owner), owner)
        print("Impact paths, dependencies and owner evidence passed", flush=True)

        manifest = json_file(P02 / "manifest.json")
        labels = cases["P02-H01"]["context"]["claim_pair"]
        values = sorted(manifest["claims"][label]["value"] for label in labels)
        section = enter(page, args.base, engineering)
        [conflict] = [
            item
            for item in all_findings(section, "conflict", "open")
            if sorted(claim["value"] for claim in item["claims"]) == values
        ]
        article = finding(section, conflict)
        compare(page, article, conflict)
        submit_review(article, "accept", 201)
        section = enter(page, args.base, engineering)
        assert conflict["id"] in {
            item["id"] for item in all_findings(section, "conflict", "accepted")
        }
        print("Exact conflict citations and persisted review passed", flush=True)

        section = enter(page, args.base, support)
        assert conflict["id"] not in {
            item["id"] for item in all_findings(section, "conflict", "accepted")
        }
        [visible, *_] = all_findings(section, "conflict", "open")
        article = finding(section, visible)
        compare(page, article, visible)
        submit_review(article, "accept", 403)
        expect(article.get_by_role("alert")).to_have_text(
            "This action is unavailable to your session."
        )
        assert not errors, errors
        print(
            f"Support scope and review denial passed. Walkthrough elapsed: {perf_counter() - start:.2f} s."
        )
        browser.close()


if __name__ == "__main__":
    main()
