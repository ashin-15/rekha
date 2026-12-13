"""Verify workspace Gemini setup and evidence through the live API and worker."""

import argparse
import os
from pathlib import Path

from p05_workspace import close_citation, import_file, open_citation, question
from playwright.sync_api import expect, sync_playwright
from rekha_conversations import open_history

QUESTION = "What is the Receipt delivery window?"
SOURCE = b"# Receipt policy\n\nThe Receipt delivery window is fourteen days."


def add_key(page, label, suffix):
    page.get_by_label("Key label").fill(label)
    page.get_by_label("Google Cloud project number").fill("123456789")
    page.get_by_label("Gemini API key").fill(f"AQ.synthetic-{suffix}")
    page.get_by_role("checkbox", name="I confirmed").check()
    page.get_by_role("button", name="Add key").click()
    expect(page.get_by_text("Needs testing", exact=False)).to_be_visible()
    page.get_by_role("button", name=f"Test {label}", exact=True).click()
    expect(page.get_by_role("listitem").filter(has_text=label)).to_contain_text("Ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:3217")
    parser.add_argument("--outage-flag", required=True, type=Path)
    args = parser.parse_args()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(args.base, wait_until="networkidle")
        assert page.request.get(f"{args.base}/api/workspace/ai/settings").status == 401
        page.get_by_role("button", name="Continue with Google").click()
        expect(page.get_by_text("employee@work.example")).to_be_visible()
        page.get_by_role("button", name="Settings", exact=True).click()
        expect(page.get_by_role("heading", name="AI", exact=True)).to_be_visible()
        expect(page.get_by_text("Gemini off", exact=True)).to_be_visible()
        add_key(page, "First key", "gemini-first")
        page.get_by_role("button", name="Enable Gemini and share excerpts").click()
        expect(page.get_by_text("Gemini enabled", exact=True)).to_be_visible()
        add_key(page, "Replacement key", "gemini-second")
        page.get_by_role("button", name="Remove First key", exact=True).click()
        expect(page.get_by_text("First key", exact=True)).to_have_count(0)
        expect(page.get_by_text("Gemini enabled", exact=True)).to_be_visible()

        job = import_file(
            page,
            {"name": "receipt.md", "mimeType": "text/markdown", "buffer": SOURCE},
            "receipt",
        )
        expect(job.get_by_role("status")).to_contain_text(
            "Import complete", timeout=15000
        )
        page.get_by_role("button", name="Summarize receipt with Gemini").click()
        highlights = page.get_by_role("region", name="receipt", exact=True)
        expect(highlights).to_contain_text("fourteen days")
        cite = highlights.get_by_role("button", name="Open citation", exact=False)
        close_citation(page, open_citation(page, cite), cite)

        answer = question(page, QUESTION)
        expect(answer).to_contain_text("Gemini helped select passages from your sources")
        expect(answer).to_contain_text("fourteen days")
        open_history(page)
        page.get_by_label("Conversation question").fill(QUESTION)
        page.get_by_role("button", name="Send question").click()
        expect(page.get_by_role("article").first).to_contain_text(
            "Gemini helped select passages from your sources"
        )
        page.get_by_label("Follow-up question").fill("What is it?")
        page.get_by_role("button", name="Send question").click()
        expect(page.get_by_role("article").nth(1)).to_contain_text("fourteen days")

        args.outage_flag.touch()
        try:
            page.get_by_role("button", name="Knowledge Hub", exact=True).click()
            page.get_by_role("button", name="Summarize receipt with Gemini").click()
            expect(page.get_by_role("button", name="Retry summary")).to_be_visible()
            page.get_by_role("button", name="Ask Rekha", exact=True).click()
            page.get_by_role("button", name="Back to quick question").click()
            fallback = question(page, QUESTION)
            expect(fallback).to_contain_text("AI was unavailable")
            expect(fallback).to_contain_text("fourteen days")
        finally:
            args.outage_flag.unlink(missing_ok=True)

        page.get_by_role("button", name="Settings", exact=True).click()
        page.get_by_role("button", name="Turn off Gemini").click()
        expect(page.get_by_text("Gemini off", exact=True)).to_be_visible()
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        expect(
            page.get_by_role("button", name="Summarize receipt with Gemini")
        ).to_have_count(0)

        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(f"{args.base}/settings", wait_until="networkidle")
        expect(page.get_by_role("heading", name="AI", exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()
    print(
        "PASS live Gemini settings, rotation, citations, follow-up, outage fallback and mobile layout"
    )


if __name__ == "__main__":
    main()
