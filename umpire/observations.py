"""Operator-supplied points must be measurable in the cited images."""

import numpy as np

from . import require
from .geometry import calibrate, intersect
from .scene import CREASE

NAMES = ("pad", "bat", "break", "ground", "front-foot", "control", "ground-touch")


def locate(capture, tracking):
    cameras = [calibrate(c["calibration"]) for c in capture.cameras]
    events = {}
    for event in capture.case["observations"]:
        name = event["name"]
        require(name in NAMES and name not in events, "EVENT", "Unexpected or duplicate observation")
        times, marks = [], []
        for stream, view, mark in zip(capture.cameras, tracking["views"], event["marks"], strict=True):
            ids = [stamp[0] for stamp in stream["stamps"]]
            require(mark[0] in ids and len(mark) == 3, "EVENT", "Missing cited frame")
            index = ids.index(mark[0])
            require(0 <= mark[1] < stream["size"][0] and 0 <= mark[2] < stream["size"][1],
                    "EVENT", "Mark outside image")
            times.append(view["times"][index])
            marks.append(mark[1:])
        require(abs(times[0] - times[1]) <= .004, "EVENT", "Marks are not synchronous")
        xyz, gap = intersect(*cameras, *marks)
        require(gap <= .02, "EVENT", "Marks disagree in space")
        events[name] = dict(time=sum(times) / 2, xyz=xyz.tolist(), gap=gap,
                            bound=max(v["uncertainty"] for v in tracking["views"]) + .001)
    return events


def adjudicate(case, events, flight):
    result = {}
    if "pad" in events and "bat" in events:
        require(events["pad"]["time"] > events["bat"]["time"] + .002,
                "ORDER", "Bat-first sequence contradicts the cited times")
    if flight and ("pad" in events or "bat" in events):
        first = "bat" if "bat" in events else "pad"
        require(abs(events[first]["time"]-flight["impact_time"]) < .004,
                "ORDER", "First contact contradicts the interception time")
        if first == "pad":
            require(flight["contact"] != "edge", "ORDER", "Pad-first claim conflicts with bat contact")
    if "bat" in events and flight:
        require(flight["contact"] != "no edge", "ORDER", "Bat assertion conflicts with separation")
    if "front-foot" in events:
        x, y, z = events["front-foot"]["xyz"]
        if abs(z) < .025 and abs(x) < 1.5 and abs(y - CREASE) > .015:
            result["front-foot"] = "legal" if y < CREASE else "no ball"
        require(not (result.get("front-foot") == "no ball" and not case["no_ball"]),
                "NO_BALL", "Front-foot fault contradicts delivery status")
    if "break" in events and "ground" in events:
        broken = events["break"]
        ground = events["ground"]
        x, y, z = ground["xyz"]
        bx, by, bz = broken["xyz"]
        require(abs(by) < .04 and abs(bx) < .16 and .65 < bz < .85,
                "EVENT", "Break point is outside the wicket")
        if abs(ground["time"] - broken["time"]) < .002 and abs(z) < .025 and abs(x) < 1.5:
            if abs(y - CREASE) > .015:
                result["ground"] = "out" if y > CREASE else "not out"
    if "control" in events and "ground-touch" in events:
        control = events["control"]
        touch = events["ground-touch"]
        require(abs(touch["xyz"][2]) < .06, "EVENT", "Ground mark is above the surface")
        delta = touch["time"] - control["time"]
        if abs(delta) > control["bound"] + touch["bound"]:
            result["catch"] = "out" if delta > 0 else "not out"
    return result
