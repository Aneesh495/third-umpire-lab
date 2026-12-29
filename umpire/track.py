"""Stereo observations and a piecewise ballistic fit with a free bounce time."""

import numpy as np

from . import LabError, require
from .clock import align, check_mark, pair
from .geometry import calibrate, check_grid, intersect
from .scene import MARKER_HEIGHT, detect


def inspect_view(stream, frames):
    clock = align(stream["hz"], stream["pulses"])
    camera = calibrate(stream["calibration"])
    grid = check_grid(camera, stream["calibration"], stream["check_grid"]) if "check_grid" in stream else None
    marker = check_mark(clock, stream["pulses"], stream["check_mark"]) if "check_mark" in stream else None
    require(grid is None or grid["max_px"] <= 2, "GRID", "Withheld reprojection exceeds two pixels")
    require(marker is None or marker <= .001, "CLOCK", "Withheld clock marker exceeds one millisecond")
    stamps = stream["stamps"]
    require(len(frames) == len(stamps) and 8 <= len(stamps) <= 240, "FRAMES", "Bad frame count")
    require(all(len(s) == 2 and all(type(v) is int for v in s) and 0 <= s[1] < 10**15 for s in stamps),
            "FRAMES", "Expected integer frame IDs and device ticks")
    ids, ticks = np.asarray(stamps).T
    require(0 <= ids[0] <= ids[-1] <= 10000 and np.all(np.diff(ids) > 0) and np.all(np.diff(ticks) > 0) and stream["impact"] in ids,
            "FRAMES", "Frame order or impact invalid")
    times = clock.time(ticks)
    require(times[0] < times[-1] <= times[0] + 4, "FRAMES", "Capture exceeds four seconds")
    hits = [detect(frame) for frame in frames]
    impact = float(times[list(ids).index(stream["impact"])])
    return dict(id=stream["id"], frames=ids.tolist(), times=times.tolist(), hits=hits, impact=impact,
                missing=[int(n) for n in sorted(set(range(ids[0], ids[-1] + 1)) - set(ids))],
                grid=grid, marker_error_s=marker, rms=camera.rms, uncertainty=clock.bound), camera


def triangulate(views, cameras):
    left, right = views
    rows, gaps = [], []
    for i, j in pair(left["times"], right["times"]):
        time = (left["times"][i] + right["times"][j]) / 2
        points = []
        for k in (0, 1):
            first, second = left["hits"][i][k], right["hits"][j][k]
            if first is None or second is None:
                points.append(None)
                continue
            try:
                xyz, gap = intersect(*cameras, first, second)
            except LabError:
                points.append(None)
                continue
            if k == 1:
                xyz[2] -= MARKER_HEIGHT
            points.append(xyz.tolist() if gap < .03 else None)
            gaps.append(gap)
        rows.append(dict(indices=[i, j], t=time, ball=points[0], bat=points[1]))
    return rows, gaps


def fit(times, xyz, radius):
    """Fit horizontal velocity and two vertical velocities joined at ground level."""
    t = np.asarray(times)
    p = np.asarray(xyz)
    if len(t) < 12 or np.ptp(t) < .16:
        return None
    trial = t[np.argmin(p[:, 2])]
    best = None
    for bounce in np.linspace(trial - .022, trial + .022, 89):
        d = t - bounce
        if np.count_nonzero(d < 0) < 4 or np.count_nonzero(d >= 0) < 5:
            continue
        vertical = np.column_stack([np.minimum(d, 0), np.maximum(d, 0)])
        height = p[:, 2] - radius + 4.905 * d**2
        speed = np.linalg.lstsq(vertical, height, rcond=None)[0]
        if not (-20 < speed[0] < -1 and .25 < speed[1] < -speed[0] * 1.1):
            continue
        residual = np.mean((height - vertical @ speed)**2)
        if best is None or residual < best[0]:
            best = residual, bounce, speed
    if best is None:
        return None
    error, bounce, speed = best
    horizontal = np.column_stack([np.ones(len(t)), t])
    center, velocity = np.linalg.lstsq(horizontal, p[:, :2], rcond=None)[0]
    if not (-55 < velocity[1] < -2 and abs(velocity[0]) < 10):
        return None
    residual = p[:, :2] - horizontal @ np.array([center, velocity])
    rms = float(np.sqrt(error + np.mean(np.sum(residual**2, axis=1))))
    if rms > .035:
        return None
    return dict(bounce=float(bounce), center=center.tolist(), velocity=velocity.tolist(),
                vertical=speed.tolist(), rms=rms, count=len(t))


def evaluate(model, time, radius):
    d = time - model["bounce"]
    xy = np.array(model["center"]) + np.array(model["velocity"]) * time
    z = radius + model["vertical"][int(d >= 0)] * d - 4.905 * d**2
    return [*xy.tolist(), float(z)]


def fly(rows, views, radius):
    impact_time = sum(v["impact"] for v in views) / 2
    clock_bound = max(v["uncertainty"] for v in views) + abs(views[0]["impact"] - views[1]["impact"]) / 2
    valid = [r for r in rows if r["ball"] is not None and r["t"] <= impact_time + .001]
    model = fit([r["t"] for r in valid], [r["ball"] for r in valid], radius)
    if model is None:
        return None
    pitch = evaluate(model, model["bounce"], radius)
    impact = evaluate(model, impact_time, radius)
    arrival = -model["center"][1] / model["velocity"][1]
    target = evaluate(model, arrival, radius)
    nearest = min(valid, key=lambda r: abs(r["t"] - impact_time))
    span = max(r["t"] for r in valid) - model["bounce"]
    uncertainty = (model["rms"] + .009 * max(v["rms"] for v in views)) * (1 + (arrival - impact_time) / span)
    uncertainty += abs(model["velocity"][1]) * clock_bound
    contact = "uncertain"
    clearance = None
    if nearest["bat"] is not None and abs(nearest["t"] - impact_time) <= .004:
        clearance = float(np.linalg.norm(np.subtract(nearest["bat"], nearest["ball"])))
        if clearance < radius + .025:
            contact = "edge"
        if clearance > radius + .09:
            contact = "no edge"
    cited = [v["times"].index(v["impact"]) for v in views]
    supported = nearest["indices"] == cited and abs(nearest["t"] - impact_time) <= .004 and clock_bound < .002
    if not supported:
        contact, clearance = "uncertain", None
    projectable = (supported and 0 < arrival - impact_time < .4 and pitch[1] > impact[1] > 0
                   and target[2] >= 0 and uncertainty < .035)
    # Project the local timing term along lateral velocity for the impact line.
    lateral = model["rms"] + .009 * max(v["rms"] for v in views) + abs(model["velocity"][0]) * clock_bound
    return dict(model=model, impact_time=impact_time, arrival=arrival, pitch=pitch, impact=impact,
                impact_sigma_m=lateral,
                target=target, uncertainty=uncertainty, contact=contact, clearance=clearance,
                contact_supported=supported, projectable=projectable, clock_bound=clock_bound)


def track(capture):
    require(len(capture.cameras) == len(capture.frames) == 2, "VIEWS", "Two views required")
    views, cameras = zip(*(inspect_view(*v) for v in zip(capture.cameras, capture.frames)))
    rows, gaps = triangulate(views, cameras)
    visible = {r["indices"][0] for r in rows if r["ball"] is not None}
    intervals = []
    start = None
    for index in range(len(views[0]["times"])):
        if index not in visible:
            if start is None:
                start = index
        elif start is not None:
            intervals.append([views[0]["times"][start], views[0]["times"][index-1]])
            start = None
    if start is not None:
        intervals.append([views[0]["times"][start], views[0]["times"][-1]])
    return dict(views=list(views), rows=rows, ray_gaps=gaps, occlusion_intervals_s=intervals,
                flight=fly(rows, views, capture.case["wicket"][3]))
