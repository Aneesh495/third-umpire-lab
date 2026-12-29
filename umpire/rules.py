"""A deliberately narrow Appendix D player-review model for bounced deliveries."""

import json
from pathlib import Path

from . import require

PROFILES = json.loads(Path(__file__).with_name("profiles.json").read_text())
KINDS = ("lbw", "edge", "catch", "runout", "stumping", "front-foot")


def boundaries(profile, wicket):
    require(profile in PROFILES, "PROFILE", "Unknown competition edition")
    half, top, bail, radius = wicket
    require(.112 <= half <= .117 and .70 <= top <= .72 and 0 <= bail <= .0127
            and .035 <= radius <= .037, "WICKET", "Dimensions outside supported range")
    return half, top + (bail if PROFILES[profile]["top"] == "bails" else 0), radius


def zone(x, z, half, top, radius):
    dx, dz = max(abs(x) - half, 0), max(z - top, -z, 0)
    if dx == dz == 0:
        return "hitting"
    return "umpire's call" if dx**2 + dz**2 <= radius**2 else "missing"


def line(x, half, radius):
    if abs(x) <= half:
        return "in line"
    side = "off" if x > 0 else "leg"
    return ("umpire's call " if abs(x) <= half + radius else "outside ") + side


def lbw(profile, wicket, flight, original, attempt):
    half, top, radius = boundaries(profile, wicket)
    pitch, impact, target = (flight[k] for k in ("pitch", "impact", "target"))
    landing = line(pitch[0], half, 0)
    contact = line(impact[0], half, radius)
    hit = zone(target[0], target[2], half, top, radius)
    receipt = dict(landing=landing, impact=contact, wicket=hit, top_m=top,
                   half_width_m=half, radius_m=radius, attempt=attempt)
    if landing == "outside leg":
        return "not out", "pitched outside leg", receipt
    if contact.startswith("outside") and (attempt or contact.endswith("leg")):
        return "not out", "impact outside the permitted line", receipt
    if hit == "missing":
        return "not out", "wickets missed", receipt
    if hit == "umpire's call" or (contact.startswith("umpire") and (attempt or contact.endswith("leg"))):
        return original, "umpire's call", receipt
    distance = impact[1]
    if original == "not out" and contact == "in line" and (
            distance >= 3 or (2.5 < distance < 3 and pitch[1] - distance < .4)):
        return original, "interception distance", receipt
    return "out", "all LBW conditions met", receipt


def decide(case, flight, sound, events):
    kind, original = case["kind"], case["original"]
    if kind == "front-foot":
        foot = events.get("front-foot")
        return (foot or "review", "landing position", {})
    if case["no_ball"] or events.get("front-foot") == "no ball":
        if kind in ("lbw", "stumping", "catch"):
            return "not out", "no ball", {}
    if kind in ("runout", "stumping"):
        if kind == "stumping" and (case["attempt_run"] or not case["keeper"]):
            return "not out", "stumping conditions fail", {}
        ground = events.get("ground")
        return ground or "review", "ground at wicket break", {}
    if not flight or not flight["contact_supported"]:
        return "review", "insufficient stereo contact evidence", {}
    if sound["label"] == "uncertain" or sound["label"] != flight["contact"]:
        return "review", "contact evidence incomplete or conflicting", {}
    if kind == "edge":
        return sound["label"], "sound and geometry agree", {}
    if kind == "catch":
        if sound["label"] != "edge":
            return "not out", "no bat contact", {}
        return events.get("catch") or "review", "control and ground contact", {}
    if sound["label"] == "edge":
        return "not out", "bat first", {}
    if not flight["projectable"]:
        return "review", "flight uncertainty", {}
    return lbw(case["profile"], case["wicket"], flight, original, case["attempt"])


def choices(case, decision, reason):
    allowed = ["defer"]
    if decision == "review":
        return allowed
    allowed.append(decision)
    if case["kind"] == "lbw" and reason == "all LBW conditions met" and case["original"] == "not out":
        # The reviewer can decline to overturn an original decision on insufficient evidence.
        allowed.append("not out")
    return allowed
