"""Run native and browser rule implementations on the same measured cases."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from umpire.rules import PROFILES
from umpire.storage import digest, encode

ROOT = Path(__file__).resolve().parents[1]


def compare(rows, chrome):
    cases = []
    inputs = []
    expected = []
    for row in rows:
        result = row["record"]
        policy = result["rules"]
        if not policy:
            continue
        case = result["case"]
        flight = result["tracking"]["flight"]
        cases.append([case, flight, PROFILES[case["profile"]]])
        pitch, impact, target = (flight[k] for k in ("pitch", "impact", "target"))
        values = [policy["half_width_m"], policy["top_m"], policy["radius_m"], target[0], target[2],
                  pitch[0], impact[0], impact[1], pitch[1]-impact[1], int(case["attempt"]),
                  int(case["original"] == "out")]
        inputs.append(" ".join(map(str, values)))
        expected.append([policy["wicket"], result["decision"]])
    with tempfile.TemporaryDirectory() as directory:
        tool = Path(directory) / "zone"
        subprocess.run(["c++", "-std=c++17", "-O2", str(ROOT/"research/zone.cpp"), "-o", str(tool)],
                       check=True, timeout=30)
        raw = subprocess.run([tool], input="\n".join(inputs), text=True, capture_output=True, check=True, timeout=10)
        native = [s.split("|") for s in raw.stdout.splitlines()]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page()
        page.add_script_tag(path=ROOT/"umpire/web/rules.js")
        values = page.evaluate("(rows)=>rows.map(row=>browserRule(...row))", cases)
        web = [[v["wicket"], v["outcome"]] for v in values]
        version = browser.version
        browser.close()
    if not cases or native != web or len(expected) != len(native):
        raise ValueError("Mismatch between native and browser")
    for (zone, outcome), (expected_zone, decision) in zip(native, expected):
        if zone != expected_zone or decision not in ("review", outcome):
            raise ValueError("Policy disagreement")
    return dict(cases=len(cases), browser=version, results_sha256=digest(encode(native)),
                deferred=sum(r[1]=="review" for r in expected), native=native, web=web)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--chrome")
    args = parser.parse_args()
    rows = [json.loads(s) for s in (args.directory/"cases.jsonl").read_text().splitlines()]
    report = compare(rows, args.chrome)
    (args.directory / "parity.json").write_bytes(encode(report))
    print({key: report[key] for key in ("cases", "browser", "deferred")})
