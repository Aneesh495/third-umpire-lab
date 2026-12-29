"""Run the frozen held-out protocol one delivery at a time."""

import argparse
import hashlib
import json
import platform
import resource
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from umpire.clock import align
from umpire.fixtures import GROUPS, delivery
from umpire.geometry import calibrate
from umpire.review import review
from umpire.storage import digest, encode, source_hash, stage
from umpire.train import SPLITS

from .audit import audit


def research_hash():
    root = Path(__file__).parent
    files = [*root.glob("*.py"), *root.glob("*.cpp"), *root.glob("*.c"), *root.glob("*.json")]
    return digest(encode({f.name: digest(f.read_bytes()) for f in files}))


def fingerprint(capture):
    sha = hashlib.sha256(encode([capture.case, capture.cameras, capture.microphones]))
    for image in (im for view in capture.frames for im in view):
        sha.update(image)
    for pcm in capture.samples:
        sha.update(pcm)
    return sha.hexdigest()


def measure(capture, truth, record):
    views = record["tracking"]["views"]
    errors = dict(grid_px=[], clock_ms=[], frame_ms=[], pair_ms=[], fit_mm=[], crossing_mm=[],
                  impact_mm=[], bounce_ms=[], acoustic_ms=[], marks_mm=[])
    for stream, view, reference in zip(capture.cameras, views, truth["cameras"]):
        camera = calibrate(stream["calibration"])
        delta = camera.project(reference["grid"]) - reference["pixels"]
        errors["grid_px"].extend(np.linalg.norm(delta, axis=1).tolist())
        clock = align(stream["hz"], stream["pulses"])
        errors["clock_ms"].append(1000*abs(clock.time(reference["check_tick"])-reference["check_time"]))
        errors["frame_ms"].extend(1000*abs(t-s) for t, s in zip(view["times"], reference["times"]))
    for row in record["tracking"]["rows"]:
        a, b = row["indices"]
        left, right = truth["cameras"]
        errors["pair_ms"].append(1000*abs(left["times"][a]-right["times"][b]))
        if row["ball"] is not None and row["t"] <= .001:
            p = np.mean([v["positions"][i] for v, i in zip(truth["cameras"], row["indices"])], axis=0)
            errors["fit_mm"].append(1000*np.linalg.norm(p-row["ball"]))
    flight = record["tracking"]["flight"]
    if flight and flight["projectable"]:
        for key in ("impact", "target"):
            label = "impact_mm" if key == "impact" else "crossing_mm"
            errors[label].append(1000*np.linalg.norm(np.subtract(truth[key], flight[key])))
        errors["bounce_ms"].append(1000*abs(truth["bounce"]-flight["model"]["bounce"]))
    for event, timestamp in zip(record["sound"]["events"], truth["arrivals"]):
        if event["time"] is not None:
            errors["acoustic_ms"].append(1000*abs(event["time"]-timestamp))
    for name, point in record["events"].items():
        errors["marks_mm"].append(1000*np.linalg.norm(np.subtract(point["xyz"], truth["marks"][name][1])))
    return errors


def run_case(seed):
    group = GROUPS[(seed-SPLITS["held_out"][0]) % len(GROUPS)]
    capture, truth = delivery(group, seed)
    record = review(capture)
    return dict(seed=seed, group=group, input_sha256=fingerprint(capture), truth=truth, record=record,
                errors=measure(capture, truth, record), independent=audit(capture, record))


def distribution(values):
    if not values:
        return {"n": 0}
    median, p95, worst = np.percentile(values, [50, 95, 100])
    return dict(n=len(values), median=median, p95=p95, max=worst)


def confusion(rows, baseline=False):
    counts = Counter()
    for row in rows:
        sound = row["record"]["sound"]
        edge = row["truth"]["edge"]
        label = sound["baseline"] if baseline else {"edge": True, "no edge": False}.get(sound["label"])
        if label is None:
            counts["abstain_edge" if edge else "abstain_other"] += 1
        elif edge:
            counts["tp" if label else "fn"] += 1
        else:
            counts["fp" if label else "tn"] += 1
    tp, tn = counts["tp"], counts["tn"]
    positive, negative = tp + counts["fn"], tn + counts["fp"]
    return dict(counts, sensitivity=tp/positive if positive else None,
                specificity=tn/negative if negative else None,
                coverage=(positive+negative)/len(rows))


def summary(rows):
    by_group = {g: [r for r in rows if r["group"] == g] for g in GROUPS}
    error = {k: distribution([v for r in rows for v in r["errors"][k]]) for k in rows[0]["errors"]}
    matched = [r for r in rows if r["record"]["sound"]["label"] != "uncertain"]
    marginal = [r for r in rows if r["record"]["rules"].get("wicket") == "umpire's call"]
    for group in by_group.values():
        if len(group) != 30 or set(r["record"]["case"]["profile"] for r in group) != {"cup-2024", "test-2026"}:
            raise ValueError("Unbalanced profile coverage")
    if set(r["truth"]["sound"] for r in by_group["no-edge"]) != {"foot", "pad", "quiet"}:
        raise ValueError("Missing non-bat confounder")
    if set(r["truth"]["marks"]["ground-touch"][0] for r in by_group["catch"]) != {30, 32}:
        raise ValueError("Missing catch order")
    if not all(r["record"]["decision"] == "review" for g in ("occluded", "missing-mic")
               for r in by_group[g]):
        raise ValueError("Missing-channel review escaped deferral")
    return dict(version=1, origin="generated", split=SPLITS["held_out"], cases=len(rows),
                groups={g: dict(Counter(r["record"]["decision"] for r in group)) for g, group in by_group.items()},
                abstentions=sum(r["record"]["decision"] == "review" for r in rows),
                marginal_wicket=len(marginal), errors=error, acoustic=confusion(rows),
                independent_events=sum(r["independent"]["event_decision"] is not None for r in rows),
                marginal_outcomes=dict(Counter(r["record"]["decision"] for r in marginal)),
                impact_line_deferrals=sum(r["record"]["reason"] == "uncertainty at the impact line" for r in rows),
                timing_only=confusion(rows, True), matched_timing_only=confusion(matched, True),
                by_sound={s: dict(Counter(r["record"]["sound"]["label"] for r in rows if r["truth"]["sound"] == s))
                          for s in ("bat", "pad", "echo", "quiet", "foot")},
                independent_crossing_mm=distribution([1000*r["independent"]["crossing_m"]
                    for r in rows if r["independent"]["crossing_m"] is not None]),
                independent_onset_ms=distribution([1000*t for r in rows for t in r["independent"]["onset_s"]]))


def campaign(destination, revision):
    start = time.monotonic()
    with stage(destination) as path:
        rows = []
        with (path / "cases.jsonl").open("wb") as output:
            for seed in range(*SPLITS["held_out"]):
                row = run_case(seed)
                output.write(encode(row) + b"\n")
                rows.append(row)
        metrics = summary(rows)
        (path / "summary.json").write_bytes(encode(metrics))
        provenance = dict(source=source_hash(), campaign_source=research_hash(), revision=revision, platform=platform.platform(),
                          python=sys.version, numpy=np.__version__, opencv=cv2.__version__,
                          wall_s=time.monotonic()-start, peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          rss_unit="bytes" if sys.platform=="darwin" else "KiB",
                          inputs=digest((path / "cases.jsonl").read_bytes()), results=digest(encode(metrics)))
        (path / "run.json").write_bytes(encode(provenance))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--revision", default="working-tree")
    args = parser.parse_args()
    campaign(args.destination, args.revision)
