"""Run against disposable live API/web servers with provisioned local MiniLM.

Requires Playwright, AIGNITE_E2E_ENGINEERING_CREDENTIAL and
AIGNITE_E2E_SUPPORT_CREDENTIAL. Worker uses the inherited API environment.
"""

import argparse
import os
import subprocess
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

API_ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3108")
    parser.add_argument(
        "--artifacts", type=Path, default=Path("/tmp/aignite-vector-browser-results")
    )
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    engineering = os.environ["AIGNITE_E2E_ENGINEERING_CREDENTIAL"]
    support = os.environ["AIGNITE_E2E_SUPPORT_CREDENTIAL"]
    with (args.artifacts / "worker.log").open("w") as log:
        worker = subprocess.Popen(
            [str(API_ROOT / ".venv/bin/python"), "-m", "p03.worker"],
            cwd=API_ROOT,
            stdout=log,
            stderr=log,
        )
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                try:
                    page = browser.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(args.base)
                    page.wait_for_load_state("networkidle")
                    page.screenshot(path=str(args.artifacts / "connection.png"))

                    def connect(token):
                        page.get_by_label("API session credential").fill(token)
                        page.get_by_role("button", name="Connect", exact=True).click()

                    def search():
                        page.get_by_role("button", name="Query", exact=True).click()
                        page.get_by_label("Search terms").fill("vehicle maintenance")
                        page.get_by_role(
                            "button", name="Search sources", exact=True
                        ).click()
                        return page.get_by_role("region", name="Search results")

                    connect(engineering)
                    page.get_by_role("button", name="Sources", exact=True).click()
                    page.get_by_label("Source file").set_input_files(
                        {
                            "name": "motoring.txt",
                            "mimeType": "text/plain",
                            "buffer": b"Automobiles require periodic servicing.",
                        }
                    )
                    page.get_by_label("Source key").fill("vector-browser-motoring")
                    page.get_by_role("button", name="Import source", exact=True).click()
                    expect(
                        page.get_by_role("region", name="Latest import")
                    ).to_contain_text("Import complete", timeout=90_000)
                    # Ingestion commits before background embeddings; poll readiness
                    # through the same web proxy before asserting the rendered result.
                    deadline = time.monotonic() + 90
                    while True:
                        response = page.request.post(
                            args.base + "/api/workspace/search",
                            headers={"Authorization": "Bearer " + engineering},
                            data={"query": "vehicle maintenance", "limit": 10},
                        )
                        if response.ok and response.json()["hits"]:
                            hit = response.json()["hits"][0]["evidence"]
                            break
                        if time.monotonic() >= deadline:
                            raise AssertionError(
                                "Background embeddings did not become searchable"
                            )
                        time.sleep(0.5)
                    results = search()
                    expect(results.locator(".passage")).to_have_text(
                        "Automobiles require periodic servicing."
                    )
                    results.get_by_role(
                        "button", name="Open citation", exact=False
                    ).click()
                    dialog = page.get_by_role("dialog", name="Source citation")
                    expect(dialog.locator("blockquote")).to_have_text(hit["quote"])
                    expect(
                        dialog.get_by_text(hit["source"]["version_id"], exact=True)
                    ).to_be_visible()
                    page.screenshot(
                        path=str(args.artifacts / "semantic-citation.png"),
                        full_page=True,
                    )
                    page.keyboard.press("Escape")
                    page.get_by_role("button", name="Disconnect", exact=True).click()
                    connect(support)
                    expect(search()).to_contain_text("No matching sources")
                    denied = page.request.get(
                        args.base + "/api/workspace/evidence/" + hit["id"],
                        headers={"Authorization": "Bearer " + support},
                    )
                    missing = page.request.get(
                        args.base
                        + "/api/workspace/evidence/ev_00000000000000000000000000000000",
                        headers={"Authorization": "Bearer " + support},
                    )
                    assert denied.status == missing.status == 404
                    assert {
                        key: value
                        for key, value in denied.json().items()
                        if key != "request_id"
                    } == {
                        key: value
                        for key, value in missing.json().items()
                        if key != "request_id"
                    }
                    page.get_by_role("button", name="Disconnect", exact=True).click()
                    connect(engineering)
                    search().get_by_role(
                        "button", name="Open citation", exact=False
                    ).click()
                    page.get_by_role(
                        "button", name="Delete this source", exact=True
                    ).click()
                    page.get_by_role("button", name="Delete source", exact=True).click()
                    expect(page.get_by_role("dialog")).to_have_count(0)
                    expect(
                        page.get_by_text("Cleanup complete", exact=False)
                    ).to_be_visible(timeout=90_000)
                    expect(search()).to_contain_text("No matching sources")
                    assert not errors, errors
                    print(
                        "PASS: browser upload, semantic search, exact citation, role isolation, deletion; no page errors"
                    )
                finally:
                    browser.close()
        finally:
            worker.terminate()
            try:
                worker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(timeout=10)


if __name__ == "__main__":
    main()
