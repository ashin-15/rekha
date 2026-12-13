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
        expect(status).to_contain_text("AI is off")
        expect(status).to_contain_text("Matches the words you enter")
        help_control = status.get_by_text("About these features")
        help_control.focus()
        page.keyboard.press("Enter")
        expect(status).to_contain_text("Your administrator can help turn these on")
        expect(status.get_by_role("link", name="Set up enhanced search")).not_to_be_visible()
        status.get_by_text("For administrators").click()
        expect(status.get_by_role("link", name="Set up enhanced search")).to_be_visible()
        expect(status.get_by_role("link", name="Set up local AI answers")).to_be_visible()
        assert "AIGNITE_" not in status.inner_text()
        page.get_by_role("tab", name="Ask a question").click()
        page.get_by_label("Your question").fill("What depends on checkout?")
        page.get_by_role("button", name="Get answer").click()
        expect(page.get_by_text("Rekha used rules to find information in your sources.")).to_be_visible()
        navigation = page.get_by_role("navigation", name="Workbench desks")
        page.route("**/api/workspace/ai/status", lambda route: route.fulfill(
            status=200, json={"answer_route": "ollama", "semantic_search": "ready"}
        ))
        navigation.get_by_role("button", name="Overview").click()
        navigation.get_by_role("button", name="Ask Rekha").click()
        expect(status).to_contain_text("Local AI (Ollama) is set up")
        expect(status).to_contain_text("some sources may still be processing")
        page.unroute_all()
        page.route("**/api/workspace/ai/status", lambda route: route.fulfill(
            status=200, json={"answer_route": "gemini", "semantic_search": "unavailable"}
        ))
        navigation.get_by_role("button", name="Overview").click()
        navigation.get_by_role("button", name="Ask Rekha").click()
        expect(status).to_contain_text("Cloud AI (Gemini) is set up")
        expect(status).to_contain_text("Enhanced search is unavailable")
        page.unroute_all()
        page.route("**/api/workspace/ai/status", lambda route: route.fulfill(status=503))
        navigation.get_by_role("button", name="Overview").click()
        navigation.get_by_role("button", name="Ask Rekha").click()
        expect(status).to_contain_text("couldn’t check how answers and search are set up")
        for width in (390, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            for theme in ("light", "dark"):
                page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
                expect(status).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        browser.close()


if __name__ == "__main__":
    main()
