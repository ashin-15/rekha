"""Exercise Knowledge Hub's WebDAV administration with the disposable R6 fixture."""

import argparse
import json
import os
import shutil
from pathlib import Path
from time import monotonic, sleep

from p05_workspace import connect
from playwright.sync_api import expect, sync_playwright
from rekha_inventory import document_row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3152")
    parser.add_argument("--provider", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads((args.provider / "credentials.json").read_text())
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(args.base)
        connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        integration = page.get_by_role("region", name="WebDAV integration")
        integration.get_by_role("button", name="Configure WebDAV").click()
        integration.get_by_label("Collection URL").fill(
            f"http://127.0.0.1:{config['port']}/dav/"
        )
        for label, role in (
            ("Inventory account", "inventory"),
            ("Engineering reader", "engineering"),
            ("Support reader", "support"),
        ):
            group = integration.get_by_role("group", name=label)
            group.get_by_label("Username").fill(role)
            group.get_by_label("Password").fill(config["users"][role])
        integration.get_by_role("button", name="Save configuration").click()
        expect(integration.get_by_label("Collection URL")).to_have_count(0)
        integration.get_by_role("button", name="Test connection").click()
        history = integration.get_by_role("region", name="Recent WebDAV runs")
        expect(
            history.get_by_role("listitem").filter(has_text="Connection test")
        ).to_contain_text("Succeeded", timeout=15_000)
        integration.get_by_role("button", name="Sync now").click()
        expect(
            history.get_by_role("listitem").filter(has_text="Collection sync")
        ).to_contain_text("Succeeded", timeout=15_000)
        inventory = page.get_by_role("region", name="Documents")
        row = inventory.get_by_role("row").filter(has_text="r6-beacon.md")
        deadline = monotonic() + 10
        while monotonic() < deadline:
            if inventory.get_by_role("table").count():
                row = document_row(page, "r6-beacon.md")
                if row.count():
                    break
            inventory.get_by_role("button", name="Refresh documents").click()
            sleep(0.2)
        expect(row).to_contain_text("WebDAV")
        expect(row).to_contain_text("Indexed")
        for secret in config["users"].values():
            assert secret not in integration.inner_text()
        page.get_by_role("button", name="Disconnect").click()
        connect(page, os.environ["AIGNITE_SUPPORT_CREDENTIAL"])
        page.get_by_role("button", name="Knowledge Hub", exact=True).click()
        expect(document_row(page, "r6-support.md")).to_be_visible()
        expect(row).to_have_count(0)
        expect(integration).to_have_count(0)
        browser.close()
    print("Rekha live WebDAV administration passed.")


if __name__ == "__main__":
    main()
