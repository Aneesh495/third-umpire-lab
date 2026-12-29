"""Replay a captured campaign and its checked browser and native decisions."""

import argparse
import math
from pathlib import Path

from umpire.storage import digest, encode, read_json, source_hash
from umpire.train import SPLITS

from .audit import check, independent_rule
from .campaign import research_hash, run_case, summary


def compare(expected, actual, field="root"):
    if isinstance(expected, dict):
        check(isinstance(actual, dict) and expected.keys() == actual.keys(), field + " fields")
        for key, value in expected.items():
            compare(value, actual[key], field+"."+key)
    elif isinstance(expected, list):
        check(isinstance(actual, list) and len(expected) == len(actual), field + " count")
        for i, (first, second) in enumerate(zip(expected, actual)):
            compare(first, second, f"{field}[{i}]")
    elif isinstance(expected, float):
        check(type(actual) in (float, int) and math.isclose(expected, actual, abs_tol=1e-7, rel_tol=1e-7),
              field + " changed")
    else:
        check(expected == actual and type(expected) is type(actual), field + " changed")


def verify(directory, revision):
    metadata = read_json((directory / "run.json").read_bytes())
    check(metadata["revision"] == revision and metadata["source"] == source_hash(), "source mismatch")
    check(metadata["campaign_source"] == research_hash(), "campaign code mismatch")
    raw = (directory / "cases.jsonl").read_bytes()
    check(digest(raw) == metadata["inputs"], "case hash")
    rows = [read_json(line) for line in raw.splitlines()]
    seeds = range(*SPLITS["held_out"])
    check(len(rows) == len(seeds), "missing seeds")
    raw_summary = (directory / "summary.json").read_bytes()
    check(digest(raw_summary) == metadata["results"], "summary hash")
    compare(summary(rows), read_json(raw_summary))
    parity = read_json((directory/"parity.json").read_bytes())
    decisions = [list(independent_rule(r["record"]["case"], r["record"]["tracking"]["flight"]))
                 for r in rows if r["record"]["rules"]]
    check(parity["cases"] == len(decisions) and parity["results_sha256"] == digest(encode(decisions)),
          "parity counters")
    compare(decisions, parity["web"])
    compare(decisions, parity["native"])
    for seed, recorded in zip(seeds, rows):
        compare(read_json(encode(run_case(seed))), recorded)
    print(f"Replayed {len(rows)} captures and {len(decisions)} rule comparisons at {revision}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()
    verify(args.directory, args.revision)
