"""Check Knowledge Hub backpressure and status recovery in Chromium."""

import argparse
import os
import re
import shutil
from collections import Counter
from time import monotonic
from uuid import uuid4

from p05_workspace import connect, search
from playwright.sync_api import expect, sync_playwright

API = "/api/workspace/"
UPLOADS = f"**{API}ingestions"
JOBS = f"**{API}jobs/**"


def sources(count, prefix):
    return [
        {
            "name": f"{prefix}-{index}.md",
            "mimeType": "text/markdown",
            "buffer": f"# Import verification\n\nVerification token {prefix}{index}.".encode(),
        }
        for index in range(count)
    ]


def submit(page, files):
    page.get_by_role("button", name="Knowledge Hub", exact=True).click()
    page.get_by_role("button", name="Import Source", exact=True).click()
    page.get_by_label("Source file").set_input_files(files)
    page.get_by_role(
        "button",
        name="Import sources" if len(files) > 1 else "Import source",
        exact=True,
    ).click()


def row(page, file):
    return page.get_by_role("region", name=f"Import {file['name']}", exact=True)


def mock_job(route, status, total=1):
    failed = int(status == "partial_failure")
    route.fulfill(
        json={
            "id": route.request.url.rsplit("/", 1)[-1],
            "kind": "ingestion",
            "status": status,
            "counts": {
                "total": total,
                "failed": failed,
                "succeeded": total - failed if status != "queued" else 0,
                "unchanged": 0,
            },
            "errors": [{"input_index": 1, "code": "invalid_source"}] if failed else [],
        }
    )


def request_index(route):
    match = re.search(rb'filename="bulk-(\d+)\.md"', route.request.post_data_buffer)
    assert match
    return int(match[1])


def mock(page):
    files = sources(24, "bulk")
    posts = Counter()
    checks = Counter()
    accepted = set()
    upload_order = []
    peak_backlog = 0
    held = []
    throttle_at = None
    requests_after_throttle = []

    def timestamp_request():
        if throttle_at is not None:
            requests_after_throttle.append(monotonic() - throttle_at)

    def upload(route):
        nonlocal peak_backlog
        timestamp_request()
        index = request_index(route)
        upload_order.append(index)
        posts[index] += 1
        if index == 4 and posts[index] == 1:
            route.fulfill(status=429, json={}, headers={"Retry-After": "1"})
        elif index == 5:
            route.fulfill(status=503, json={})
        else:
            accepted.add(index)
            peak_backlog = max(peak_backlog, len(accepted))
            route.fulfill(
                status=202, json={"job_id": f"job-{index}", "rejected_sources": []}
            )

    def status(route):
        timestamp_request()
        index = int(route.request.url.rsplit("-", 1)[-1])
        checks[index] += 1
        if index in (0, 1) and checks[index] == 1:
            held.append((index, route))
        elif index == 0 and checks[index] == 2:
            route.fulfill(status=503, json={})
        elif index == 0 and checks[index] == 3:
            route.abort("connectionreset")
        elif index == 6:
            accepted.remove(index)
            route.fulfill(status=404, json={})
        else:
            accepted.remove(index)
            mock_job(
                route,
                "partial_failure" if index == 7 else "succeeded",
                total=2 if index == 7 else 1,
            )

    page.route(UPLOADS, upload)
    page.route(JOBS, status)
    submit(page, files)
    expect(row(page, files[3])).to_contain_text("Import submitted")
    expect(row(page, files[4])).to_contain_text("Waiting for upload")
    page.get_by_role("button", name="Import Source", exact=True).click()
    expect(page.get_by_role("button", name="Import in progress")).to_be_disabled()
    page.get_by_role("dialog").get_by_role("button", name="Close", exact=True).click()
    assert len(held) == 2
    page.wait_for_timeout(350)
    assert sum(posts.values()) == 4 and sum(checks.values()) == 2

    # Switch desks with both poll slots occupied and let the same batch recover.
    page.get_by_role("button", name="Ask Rekha", exact=True).click()
    page.get_by_role("button", name="Knowledge Hub", exact=True).click()
    assert len(held) == 2
    held_by_index = dict(held)
    throttle_at = monotonic()
    held_by_index[1].fulfill(status=429, json={}, headers={"Retry-After": "2"})
    mock_job(held_by_index[0], "queued")
    expect(row(page, files[0]).get_by_role("status")).to_contain_text(
        "0 of 1 sources ready"
    )
    reconnecting = page.get_by_text("Reconnecting to check import status.", exact=False)
    expect(reconnecting).to_be_visible()
    expect(row(page, files[1])).to_contain_text("Import complete", timeout=10_000)
    assert requests_after_throttle and min(requests_after_throttle) >= 1.9
    expect(reconnecting).to_be_visible()
    expect(row(page, files[0]).get_by_role("status")).to_contain_text(
        "0 of 1 sources ready"
    )
    expect(page.get_by_role("button", name="Retry status")).to_have_count(0)
    expect(page.get_by_role("progressbar", name="Files finished")).to_have_attribute(
        "value", "24", timeout=30_000
    )
    expect(row(page, files[5]).get_by_role("alert")).to_contain_text(
        "Upload acceptance unknown"
    )
    expect(row(page, files[6]).get_by_role("alert")).to_contain_text(
        "Status unavailable"
    )
    expect(row(page, files[7])).to_contain_text("Source 2: Invalid source")
    for index in set(range(24)) - {5, 6, 7}:
        expect(row(page, files[index])).to_contain_text("Import complete")
    assert peak_backlog == 4 and not accepted
    assert upload_order == [*range(5), *range(4, 24)]
    assert posts[4] == 2 and all(posts[i] == 1 for i in range(24) if i != 4)
    assert checks[0] == 4 and checks[1] == 2 and checks[6] == 1
    page.unroute(UPLOADS, upload)
    page.unroute(JOBS, status)

    expired = []

    def expire(route):
        expired.append(request_index(route))
        route.fulfill(status=401, json={})

    page.route(UPLOADS, expire)
    submit(page, files[:3])
    expect(row(page, files[0])).to_contain_text("Your session could not be verified")
    expect(row(page, files[1])).to_contain_text("File was not sent")
    expect(row(page, files[2])).to_contain_text("File was not sent")
    assert expired == [0]
    print(
        "24-file mock passed: backpressure, automatic recovery, partial rejection, unknown acceptance, and expired session."
    )


def live(page):
    connect(page, os.environ["AIGNITE_ENGINEERING_CREDENTIAL"])
    prefix = f"bulk{uuid4().hex[:10]}"
    files = sources(100, prefix)
    in_flight = {"uploads": set(), "checks": set()}
    peaks = Counter()
    totals = Counter()

    def category(request):
        if request.url.endswith(f"{API}ingestions"):
            return "uploads"
        if f"{API}jobs/" in request.url:
            return "checks"

    def started(request):
        kind = category(request)
        if kind:
            in_flight[kind].add(request)
            totals[kind] += 1
            peaks[kind] = max(peaks[kind], len(in_flight[kind]))

    def finished(request):
        kind = category(request)
        if kind:
            in_flight[kind].discard(request)

    page.on("request", started)
    page.on("requestfinished", finished)
    page.on("requestfailed", finished)
    start = monotonic()
    submit(page, files)
    expect(page.get_by_role("progressbar", name="Files finished")).to_have_attribute(
        "value", "100", timeout=180_000
    )
    elapsed = monotonic() - start
    expect(page.get_by_text("Import complete", exact=True)).to_have_count(100)
    assert (
        totals["uploads"] == 100 and peaks["uploads"] == 1 and 1 <= peaks["checks"] <= 2
    )
    for index in (0, 50, 99):
        token = f"{prefix}{index}"
        results = search(page, token)
        expect(
            results.get_by_text(f"Verification token {token}.", exact=False)
        ).to_be_visible()
    print(
        f"100 live files indexed in {elapsed:.1f}s. Peak uploads {peaks['uploads']}, peak status checks {peaks['checks']}, {totals['checks']} status checks total. Three representative files found via Search."
    )

    # The server owns accepted jobs even if the browser stops tracking them.
    def unavailable(route):
        route.fulfill(status=503, json={})

    page.route(JOBS, unavailable)
    submit(page, sources(1, f"{prefix}disconnect"))
    expect(
        page.get_by_text("Reconnecting to check import status.", exact=False)
    ).to_be_visible()
    page.get_by_role("button", name="Disconnect").click()
    expect(page.get_by_label("API session credential")).to_be_visible()
    count = totals["checks"]
    page.wait_for_timeout(2_250)
    assert totals["checks"] == count
    print("Disconnect stopped status retries.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("mock", "live"))
    parser.add_argument("--base", required=True)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(args.base, wait_until="networkidle")
            (mock if args.mode == "mock" else live)(page)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    main()
