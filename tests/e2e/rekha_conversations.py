"""Verify private saved conversations against a disposable live workspace."""

import argparse
import os
import shutil
from uuid import uuid4

from p05_workspace import close_citation, connect, import_file, open_citation
from playwright.sync_api import expect, sync_playwright
from rekha_inventory import document_row

QUESTION = "What is the Receipt delivery window?"


def open_history(page):
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("tab", name="Ask a question").click()
    page.get_by_role("button", name="Saved conversations").click()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3152")
    args = parser.parse_args()
    key = f"conversation-{uuid4().hex}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(args.base)
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        job = import_file(
            page,
            {
                "name": "receipt.md",
                "mimeType": "text/markdown",
                "buffer": b"# Synthetic receipt\n\nThe Receipt delivery window is fourteen days.",
            },
            key,
        )
        expect(job.get_by_role("status")).to_contain_text("Import complete")
        open_history(page)
        page.get_by_label("Conversation question").fill(QUESTION)
        page.get_by_role("button", name="Send question").click()
        turn = page.get_by_role("article").first
        expect(turn).to_contain_text("fourteen days")
        citation = turn.get_by_role("button", name="Open citation", exact=False).first
        close_citation(page, open_citation(page, citation), citation)

        page.reload()
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        open_history(page)
        history = page.get_by_role("complementary", name="Conversation history")
        history.get_by_role("button", name=QUESTION, exact=True).first.click()
        expect(turn).to_contain_text("fourteen days")

        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        row = document_row(page, key)
        row.get_by_role("button", name=f"Delete {key}").click()
        row.get_by_role("button", name="Confirm delete").click()
        expect(row).to_have_count(0)
        open_history(page)
        history.get_by_role("button", name=QUESTION, exact=True).first.click()
        expect(turn).to_contain_text("source evidence is no longer accessible")
        expect(
            turn.get_by_role("button", name="Open citation", exact=False)
        ).to_have_count(0)
        browser.close()
    print("Rekha live saved-conversation lifecycle passed.")


if __name__ == "__main__":
    main()
