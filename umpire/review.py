"""Review state and evidence derived from a single immutable capture."""

import re

import numpy as np

from . import require
from .observations import adjudicate, locate
from .rules import KINDS, boundaries, choices, decide, zone
from .sound import analyze
from .thermal import inspect
from .track import track


def validate(case):
    require(case["version"] == 1 and type(case["version"]) is int, "VERSION", "Expected capture v1")
    require(re.fullmatch("[a-z0-9-]{1,64}", case["id"]) and case["kind"] in KINDS,
            "CASE", "Illegal case identifier or kind")
    require(case["origin"] in ("generated", "practice"), "CASE", "Unknown provenance")
    require(case["original"] in ("out", "not out") and
            all(type(case[k]) is bool for k in ("no_ball", "keeper", "attempt", "attempt_run")),
            "CASE", "Invalid rule state")
    require(len(case["observations"]) <= 7, "CASE", "Too many observations")
    if case["origin"] == "practice":
        require(bool(case.get("permission")) and bool(case.get("capture_date")),
                "RIGHTS", "Provide the practice capture date and permission record")
    boundaries(case["profile"], case["wicket"])


def projection(case, flight):
    if not flight or not flight["projectable"]:
        return None
    half, top, radius = boundaries(case["profile"], case["wicket"])
    x, _, z = flight["target"]
    sigma = flight["uncertainty"]
    # Deterministic midpoint quadrature of a stated error model, not a measured frequency.
    grid = np.linspace(-3, 3, 41)
    weights = np.exp(-grid**2 / 2)
    xs = x + sigma * grid[:, None]
    zs = z + sigma * grid[None, :]
    hit = np.maximum(abs(xs) - half, 0)**2 + np.maximum(-zs, np.maximum(zs - top, 0))**2 <= radius**2
    probability = float(weights @ hit @ weights / weights.sum()**2)
    impact_samples = flight["impact"][0] + flight["impact_sigma_m"] * grid
    impact_probability = float(weights @ (abs(impact_samples) <= half) / weights.sum())
    return dict(target=flight["target"], sigma_m=sigma, hit_probability=probability,
                impact_in_line_probability=impact_probability,
                method="independent Gaussian axes, truncated at 3 sigma",
                zone=zone(x, z, half, top, radius), half_width_m=half, top_m=top, radius_m=radius)


def review(capture):
    case = capture.case
    validate(case)
    tracking = track(capture)
    flight = tracking["flight"]
    time = sum(v["impact"] for v in tracking["views"]) / 2
    sound = analyze(capture.microphones, capture.samples, time)
    require(capture.thermal is None or case["origin"] == "practice",
            "THERMAL", "Thermal measurements require a documented practice capture")
    thermal = inspect(capture.thermal, time)
    events = locate(capture, tracking)
    positions = adjudicate(case, events, flight)
    decision, reason, rules = decide(case, flight, sound, positions)
    forecast = projection(case, flight)
    if case["kind"] == "lbw" and rules and .1 < forecast["hit_probability"] < .9:
        decision, reason = "review", "projection crosses the hit boundary"
    if rules and decision != "review" and .1 < forecast["impact_in_line_probability"] < .9:
        impact = flight["impact"][0]
        if case["attempt"] or impact < 0:
            decision, reason = "review", "uncertainty at the impact line"
    return dict(case=case, tracking=tracking, sound=sound, thermal=thermal, events=events,
                positions=positions, forecast=forecast, decision=decision, reason=reason,
                rules=rules, choices=choices(case, decision, reason), state="pending")
