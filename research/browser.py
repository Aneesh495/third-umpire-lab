"""Exercise the exported offline workstation and preserve real reviewer actions."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from umpire.workstation import verify

REVIEWS = {
    "Borderline LBW": ("not out", "The center passes outside the off stump, with overlap."),
    "Bat edge": ("edge", "Both corrected onsets coincide with the marked bat."),
    "Doubtful transient": ("defer", "The late transient does not resolve first contact."),
    "Bail height": ("not out", "I retain the on-field decision because the estimated spread straddles the bail."),
}


def exercise(directory, out, chrome):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 970})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto((directory / "review.html").resolve().as_uri())
        page.wait_for_function("document.querySelector('#view0').getContext('2d').getImageData(0,0,1,1).data[1]>50")
        page.screenshot(path=out / "workstation.png")
        for name, (choice, reason) in REVIEWS.items():
            page.get_by_role("button", name=name, exact=True).click()
            page.locator("#bounce").click()
            page.locator("#impact").click()
            page.locator("#name").fill("Lab operator")
            page.locator("#reason").fill(reason)
            page.locator("#verdict").select_option(choice)
            page.locator("#freeze").click()
            assert page.locator("#verdict").is_disabled()
            with page.expect_download() as download:
                page.locator("#export").click()
            target = out / download.value.suggested_filename
            download.value.save_as(target)
            action = json.loads(target.read_text())
            assert verify(directory, action)["actions"] == 1
            if name == "Bail height":
                assert action["findings"]["recommendation"] == "out"
                assert action["findings"]["original"] == "not out"
                assert action["choice"] == "not out"
            if name == "Borderline LBW":
                assert action["findings"]["boundaries"]["wicket"] == "umpire's call"
        page.get_by_role("button", name="Occlusion").click()
        assert page.locator("#verdict option").count() == 1
        page.locator("#footage").click()
        for title in ("Batting leave", "Pull shot"):
            page.get_by_role("button", name=title, exact=True).click()
            page.wait_for_function("document.querySelector('#clip').readyState >= 2")
            page.locator("#notes button").last.click()
            page.wait_for_function("!document.querySelector('#clip').seeking")
            assert page.locator("#clip").evaluate("(v)=>v.videoWidth") == 960
        page.locator("#lab").click()
        page.set_viewport_size({"width": 390, "height": 840})
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        page.screenshot(path=out / "mobile.png", full_page=True)
        assert not errors, errors
        print(json.dumps({"browser": browser.version, "actions": len(REVIEWS), "observed_clips": 2}))
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--chrome")
    args = parser.parse_args()
    exercise(args.directory, args.out, args.chrome)
