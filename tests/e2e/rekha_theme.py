"""Verify Rekha theme initialization, persistence and contrast in Chromium."""

import argparse
import shutil

from playwright.sync_api import expect, sync_playwright

TEXT_PAIRS = (
    ("text-primary", "surface-canvas"),
    ("text-primary", "surface-card"),
    ("text-primary", "surface-muted"),
    ("text-primary", "chip-bg"),
    ("text-secondary", "surface-canvas"),
    ("text-secondary", "surface-card"),
    ("text-secondary", "surface-muted"),
    ("chip-text", "surface-card"),
    ("chip-text", "surface-muted"),
    ("chip-text", "chip-bg"),
    ("alert-text", "alert-bg"),
    ("alert-text", "surface-card"),
    ("verified-text", "surface-canvas"),
    ("error-text", "surface-canvas"),
    ("error-text", "surface-card"),
    ("btn-text", "btn-bg"),
)
CONTROL_PAIRS = (
    ("evidence-link", "surface-card"),
    ("evidence-link", "surface-canvas"),
    ("evidence-link", "surface-muted"),
    ("control-outline", "surface-card"),
)


def check_contrast(page):
    ratios = page.evaluate(
        """pairs => {
            const tokens = getComputedStyle(document.documentElement);
            function luminance(name) {
                const color = tokens.getPropertyValue('--' + name).trim();
                const hex = color.length === 4 ? color.replace(/[0-9a-f]/gi, c => c + c) : color;
                const srgb = hex.slice(1).match(/../g).map(v => parseInt(v, 16) / 255);
                const rgb = srgb.map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
                return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722;
            }
            return pairs.map(pair => {
                const values = pair.map(luminance);
                return (Math.max(...values) + .05) / (Math.min(...values) + .05);
            });
        }""",
        TEXT_PAIRS + CONTROL_PAIRS,
    )
    minimums = (4.5,) * len(TEXT_PAIRS) + (3,) * len(CONTROL_PAIRS)
    for pair, ratio, minimum in zip(
        TEXT_PAIRS + CONTROL_PAIRS, ratios, minimums, strict=True
    ):
        assert ratio >= minimum, (pair, ratio)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3151")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(color_scheme="light")
        page.goto(args.base)
        theme = page.get_by_role("switch", name="Dark mode")
        root = page.locator("html")
        expect(root).to_have_attribute("data-theme", "dark")
        expect(theme).to_have_attribute("aria-checked", "true")
        check_contrast(page)
        page.emulate_media(color_scheme="dark")
        expect(theme).to_have_attribute("aria-checked", "true")
        theme.focus()
        page.keyboard.press("Space")
        expect(theme).to_have_attribute("aria-checked", "false")
        check_contrast(page)
        page.keyboard.press("Space")
        expect(theme).to_have_attribute("aria-checked", "true")
        assert page.evaluate("localStorage.getItem('rekha-theme')") == "dark"
        page.emulate_media(color_scheme="dark")
        page.emulate_media(color_scheme="light")
        expect(root).to_have_attribute("data-theme", "dark")

        page.get_by_role("navigation", name="Workbench desks").get_by_role("button", name="Ask Rekha").click()
        search = page.get_by_role("tab", name="Search", exact=True)
        ask = page.get_by_role("tab", name="Ask a question")
        search.focus()
        page.keyboard.press("ArrowRight")
        expect(ask).to_be_focused()
        expect(ask).to_have_attribute("aria-selected", "true")
        expect(page.get_by_label("Your question")).to_be_visible()
        page.keyboard.press("Home")
        expect(search).to_be_focused()
        expect(page.get_by_label("Search terms")).to_be_visible()

        page.emulate_media(reduced_motion="reduce")
        assert (
            theme.evaluate("(el) => getComputedStyle(el).transitionDuration")
            == "0s, 0s, 0s"
        )
        # The saved theme must apply with every hydration bundle blocked.
        page.route("**/_next/static/**/*.js*", lambda route: route.abort())
        page.reload()
        expect(root).to_have_attribute("data-theme", "dark")
        assert root.evaluate("(el) => getComputedStyle(el).colorScheme") == "dark"

        blocked = browser.new_page(color_scheme="dark")
        blocked.add_init_script("""Object.defineProperty(window, 'localStorage', {
            get() { throw new Error('Storage disabled'); }
        });""")
        blocked.goto(args.base)
        fallback = blocked.get_by_role("switch", name="Dark mode")
        expect(fallback).to_have_attribute("aria-checked", "true")
        fallback.click()
        expect(fallback).to_have_attribute("aria-checked", "false")
        browser.close()
    print(
        "Rekha theme passed default, persistence, pre-hydration, keyboard, reduced-motion and contrast checks."
    )


if __name__ == "__main__":
    main()
