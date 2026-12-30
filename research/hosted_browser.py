"""Public review path: exact local resources, recoverable cases and lazy media."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from .split_pages import OPEN, CLOSE


def exercise(directory, old_html):
    original = old_html.read_text()
    old_data = json.loads(original.split(OPEN, 1)[1].split(CLOSE, 1)[0])
    assert all("frames" in c for c in old_data["cases"])
    assert all("video" in c for c in old_data["credits"]["clips"])
    current = (directory / "review.html").read_text()
    manifest = json.loads(current.split(OPEN, 1)[1].split(CLOSE, 1)[0])
    assert len(current.encode()) < len(original.encode()) // 4
    assert all(set(c) == {"name", "hash", "href"} for c in manifest["cases"])
    assert all("video" not in c and "media_url" in c for c in manifest["credits"]["clips"])
    for metadata, case in zip(manifest["cases"], old_data["cases"]):
        assert json.loads((directory / metadata["href"]).read_text()) == case
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=directory))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}/"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                for viewport in ({"width": 1440, "height": 970}, {"width": 390, "height": 840}):
                    page = browser.new_page(viewport=viewport)
                    requests, errors = [], []
                    page.on("request", lambda req: requests.append(urlsplit(req.url).path))
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(origin + "review.html")
                    page.get_by_text("Ready · Borderline LBW", exact=True).wait_for()
                    assert [p for p in requests if p.startswith("/payloads/")] == ["/payloads/case-0.json"]
                    page.route("**/payloads/case-1.json", lambda route: route.abort())
                    page.get_by_role("button", name="Bat edge", exact=True).click()
                    page.get_by_text("Could not load Bat edge. Select it again to retry.", exact=True).wait_for()
                    assert page.get_by_role("button", name="Borderline LBW", exact=True).get_attribute("aria-pressed") == "true"
                    page.unroute("**/payloads/case-1.json")
                    page.get_by_role("button", name="Bat edge", exact=True).click()
                    page.get_by_text("Ready · Bat edge", exact=True).wait_for()
                    assert page.get_by_role("button", name="Bat edge", exact=True).get_attribute("aria-pressed") == "true"
                    page.locator("#impact").click()
                    page.get_by_role("button", name="Borderline LBW", exact=True).click()
                    page.get_by_text("Ready · Borderline LBW", exact=True).wait_for()
                    assert requests.count("/payloads/case-0.json") == 1

                    # Hold an earlier response while selecting a newer already
                    # verified case. Release it last, both as success and failure.
                    case_names = {"borderline": "Borderline LBW", "nick": "Bat edge",
                                  "doubt": "Doubtful transient", "crease": "Run out",
                                  "blocked": "Occlusion", "high": "Bail height"}
                    for index, success in ((2, True), (3, False)):
                        item = manifest["cases"][index]
                        stale_name = case_names[item["name"]]
                        held = []
                        pattern = "**/" + item["href"]
                        page.route(pattern, lambda route: held.append(route))
                        with page.expect_request(lambda req: req.url.endswith(item["href"])):
                            page.get_by_role("button", name=stale_name, exact=True).click()
                        page.get_by_text("Loading · " + stale_name, exact=True).wait_for()
                        assert len(held) == 1
                        newer = page.get_by_role("button", name="Bat edge", exact=True)
                        newer.click()
                        page.get_by_text("Ready · Bat edge", exact=True).wait_for()
                        expected = page.locator("#verdict option").all_text_contents()
                        expected_summary = page.locator("#summary").inner_text()
                        if success:
                            with page.expect_response(lambda res: res.url.endswith(item["href"])):
                                held[0].fulfill(status=200, content_type="application/json",
                                                body=(directory / item["href"]).read_text())
                            page.wait_for_function(
                                "href => performance.getEntriesByType('resource').some(e => e.name.endsWith(href) && e.responseEnd > 0)",
                                arg=item["href"])
                        else:
                            with page.expect_event("requestfailed", predicate=lambda req: req.url.endswith(item["href"])):
                                held[0].abort()
                        # Network completion is followed by DOM rendering; two
                        # animation frames let the app's settled promise run.
                        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                        assert newer.get_attribute("aria-pressed") == "true"
                        assert page.get_by_role("button", name=stale_name, exact=True).get_attribute("aria-pressed") == "false"
                        assert page.locator("#case-load").inner_text() == "Ready · Bat edge"
                        assert page.locator("#verdict option").all_text_contents() == expected
                        assert page.locator("#summary").inner_text() == expected_summary
                        assert not page.locator("#desk .layout").evaluate("el => el.inert")
                        page.unroute(pattern)
                    assert not any(".webm" in p for p in requests)
                    assert page.evaluate("document.documentElement.scrollWidth") <= viewport["width"]
                    assert not errors, errors
                    page.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("Public initial HTML reduced by more than 75%; selected synthetic resources only; retry, cache, stale success/failure, desktop and mobile passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("old_html", type=Path)
    args = parser.parse_args()
    exercise(args.directory, args.old_html)
