"""Exercise the email account journey with simulated Neon and upstream API services."""

import os
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    base = "http://localhost:3217"
    proxy = f"{base}/api/workspace/entities"
    password = "synthetic-example-password"
    with (
        sync_playwright() as playwright,
        playwright.chromium.launch(
            executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
            or shutil.which("chromium")
        ) as browser,
    ):
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(base, wait_until="networkidle")
        expect(page).to_have_url(f"{base}/login")
        expect(page.get_by_label("API session credential")).to_have_count(0)
        assert (
            page.request.get(
                proxy, headers={"Authorization": "Bearer synthetic-rekha-source-grant"}
            ).status
            == 401
        )
        capture = os.getenv("REKHA_AUTH_SCREENSHOTS")
        if capture:
            page.screenshot(path=Path(capture) / "sign-in.png")

        page.get_by_role("link", name="Create an account").click()
        expect(page.get_by_role("heading", name="Create an account")).to_be_visible()
        email = page.get_by_label("Email address")
        password_input = page.get_by_label("Password", exact=True)
        expect(password_input).to_have_attribute("autocomplete", "new-password")
        email.fill("engineer@work.example")
        password_input.fill(password)
        page.get_by_role("button", name="Show password").click()
        expect(password_input).to_have_attribute("type", "text")
        page.get_by_role("button", name="Hide password").click()
        password_input.press("Enter")
        expect(page.get_by_role("heading", name="Explore your sources")).to_be_visible()
        expect(page.get_by_label("API session credential")).to_have_count(0)
        assert page.request.get(
            proxy, headers={"Authorization": "Bearer browser-supplied"}
        ).ok
        assert page.request.post(f"{base}/api/workspace/search", data={}).status == 403
        page.reload()
        expect(page.get_by_text("engineer@work.example")).to_be_visible()
        assert page.request.get(proxy).ok
        page.get_by_role("button", name="Sign out").click()
        expect(page).to_have_url(f"{base}/login")
        assert page.request.get(proxy).status == 401

        email.fill("engineer@work.example")
        password_input.fill("incorrect-password")
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(
            page.get_by_role("region", name="Sign in to Rekha").get_by_role("alert")
        ).to_have_text("Could not sign in. Check your email address and password.")
        password_input.fill(password)
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.get_by_role("heading", name="Explore your sources")).to_be_visible()
        assert page.request.get(proxy).ok

        mobile = browser.new_page(
            viewport={"width": 320, "height": 640}, color_scheme="dark"
        )
        mobile.goto(f"{base}/login?mode=signup", wait_until="networkidle")
        expect(mobile.get_by_role("button", name="Create account")).to_be_visible()
        assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth")
        if capture:
            mobile.screenshot(path=Path(capture) / "signup-mobile.png", full_page=True)
        mobile.get_by_label("Email address").fill("unassigned@work.example")
        mobile.get_by_label("Password", exact=True).fill(password)
        mobile.get_by_role("button", name="Create account").click()
        expect(
            mobile.get_by_role("heading", name="Explore your sources")
        ).to_be_visible()
        expect(
            mobile.get_by_role("heading", name="Request workspace access")
        ).to_have_count(0)
        assert mobile.request.get(
            proxy, headers={"Authorization": "Bearer synthetic-rekha-source-grant"}
        ).status == (200 if os.getenv("AIGNITE_WORKSPACE_SIGNING_SECRET") else 503)

    print(
        "PASS email signup, password sign-in, reload, sign-out, and authenticated source access"
    )


if __name__ == "__main__":
    main()
