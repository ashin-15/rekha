"""Import one sample dataset and check a citation in a disposable workspace."""

import argparse
import json
import os
from pathlib import Path

from p05_workspace import connect, open_citation, search
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2] / "fixtures" / "company-data"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=("enterprise-rag", "solstice"))
    parser.add_argument("--base", default="http://127.0.0.1:3152")
    args = parser.parse_args()
    records = [
        record for record in json.loads((ROOT / "manifest.json").read_text())["records"]
        if record["upload_path"].startswith(f"{args.dataset}/")
    ]
    assert records, "The selected dataset has no manifest records."
    files = sorted({ROOT / record["upload_path"] for record in records})
    expected = {path: sum(ROOT / row["upload_path"] == path for row in records) for path in files}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(args.base, wait_until="networkidle")
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        expect(page.get_by_role("region", name="Documents")).to_contain_text(
            "No documents are visible in this workspace."
        )
        for offset in range(0, len(files), 10):
            batch = files[offset : offset + 10]
            page.get_by_role("button", name="Import Source", exact=True).click()
            page.get_by_label("Source file").set_input_files([str(path) for path in batch])
            page.get_by_role("button", name="Import sources" if len(batch) > 1 else "Import source", exact=True).click()
            for path in batch:
                label = f"Import {path.name}" if len(batch) > 1 else "Latest import"
                status = page.get_by_role("region", name=label).get_by_role("status")
                expect(status).to_contain_text("Import complete", timeout=120_000)
                expect(status).to_contain_text(f"{expected[path]} of {expected[path]} sources ready")
                print(f"{path.name}: {status.inner_text().replace(chr(10), ' ')}", flush=True)
        queries = {
            "enterprise-rag": ("Incident taxonomy ownership mapping", "confluence-incident-taxonomy-and-ownership-mapping-kickoff-0771b119", "Incident taxonomy"),
            "solstice": ("INC001 DEP001 A001", "incidents-INC001", "INC001"),
        }
        for query, title, passage in (queries[args.dataset],):
            row = search(page, query).get_by_role("listitem").filter(has_text=title).first
            expect(row).to_be_visible(timeout=60_000)
            dialog = open_citation(page, row.get_by_role("button", name="Open citation", exact=False).first)
            expect(dialog.locator("blockquote")).to_contain_text(passage)
            page.keyboard.press("Escape")
            print(f"Search and citation passed: {query}", flush=True)
        browser.close()
    print(f"Verified {len(files)} files and {len(records)} sources.")


if __name__ == "__main__":
    main()
