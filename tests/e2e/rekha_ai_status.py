"""Check answer and semantic-search status through the live workspace proxy."""

import argparse

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--credential", required=True)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(args.base, wait_until="networkidle")
        page.get_by_label("API session credential").fill(args.credential)
        page.get_by_role("button", name="Connect", exact=True).click()
        page.get_by_role("navigation", name="Workbench desks").get_by_role("button", name="Ask Rekha").click()
        status = page.get_by_role("region", name="Answer and search status")
        expect(status).to_contain_text("rule-based source extraction")
        expect(status).to_contain_text("Semantic search is not configured")
        status.get_by_text("Set up local AI and semantic search").click()
        expect(status).to_contain_text("AIGNITE_EMBEDDING_MODEL_PATH")
        expect(status).to_contain_text("AIGNITE_EXPERIMENT_OLLAMA_MODEL")
        page.get_by_role("tab", name="Ask a question").click()
        page.get_by_label("Your question").fill("What depends on checkout?")
        page.get_by_role("button", name="Get answer").click()
        expect(page.get_by_text("Answer checked with rule-based source extraction.")).to_be_visible()
        navigation = page.get_by_role("navigation", name="Workbench desks")
        page.route("**/api/workspace/ai/status", lambda route: route.fulfill(
            status=200, json={"answer_route": "ollama", "semantic_search": "ready"}
        ))
        navigation.get_by_role("button", name="Overview").click()
        navigation.get_by_role("button", name="Ask Rekha").click()
        expect(status).to_contain_text("local Ollama model is configured")
        expect(status).to_contain_text("existing documents may still need indexing")
        page.unroute_all()
        page.route("**/api/workspace/ai/status", lambda route: route.fulfill(status=503))
        navigation.get_by_role("button", name="Overview").click()
        navigation.get_by_role("button", name="Ask Rekha").click()
        expect(status).to_contain_text("status is unavailable")
        browser.close()


if __name__ == "__main__":
    main()
