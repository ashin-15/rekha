"""Exercise Rekha login against a simulated Neon Auth service and mock sources."""

import os
import shutil

from p05_workspace import import_file
from playwright.sync_api import expect, sync_playwright


def main():
    base = "http://localhost:3217"
    proxy = f"{base}/api/workspace/entities"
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
        assert page.request.get(proxy).status == 401
        assert (
            page.request.post(f"{base}/api/auth/sign-up/phone", data={}).status == 404
        )
        assert (
            page.request.post(
                f"{base}/api/auth/sign-in/social", data={"provider": "github"}
            ).status
            == 400
        )
        sign_in = page.get_by_role("button", name="Continue with Google")
        expect(sign_in).to_be_enabled()
        sign_in.focus()
        expect(sign_in).to_be_focused()
        sign_in.press("Enter")
        expect(page).to_have_url(f"{base}/")
        expect(page.get_by_text("employee@work.example")).to_be_visible()
        page.reload(wait_until="networkidle")
        expect(page.get_by_text("employee@work.example")).to_be_visible()
        assert page.request.get(proxy).ok
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        expect(page.get_by_role("heading", name="Knowledge Hub", exact=True)).to_be_visible()
        import_file(
            page,
            {
                "name": "login-smoke.md",
                "mimeType": "text/markdown",
                "buffer": b"# Synthetic",
            },
            key="login-smoke",
        )
        expect(
            page.get_by_role("status").filter(has_text="Import complete")
        ).to_be_visible()
        page.get_by_role("button", name="Sign out").click()
        expect(page).to_have_url(f"{base}/login")
        assert page.request.get(proxy).status == 401
        page.goto(base)
        expect(page).to_have_url(f"{base}/login")

        outsider = browser.new_page()
        outsider.route(
            f"{base}/?neon_auth_session_verifier=approved",
            lambda route: route.continue_(
                url=f"{base}/?neon_auth_session_verifier=outsider"
            ),
        )
        outsider.goto(base, wait_until="networkidle")
        outsider.get_by_role("button", name="Continue with Google").click()
        expect(outsider).to_have_url(f"{base}/login?issue=account")
        assert outsider.request.get(proxy).status == 403

        mobile = browser.new_page(
            viewport={"width": 320, "height": 640}, color_scheme="dark"
        )
        mobile.goto(base, wait_until="networkidle")
        expect(
            mobile.get_by_role("button", name="Continue with Google")
        ).to_be_visible()
        assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth")
    print(
        "PASS simulated OAuth exchange, reload, source import, sign-out, and API access checks"
    )


if __name__ == "__main__":
    main()
