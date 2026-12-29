"""Independent checks of timing, ray geometry and decisive LBW outcomes.

No use of the product's alignment, tracking, acoustic analysis or rule functions.
"""

import math

import numpy as np


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def time_map(stream):
    ticks, times = np.asarray(stream["pulses"]).T
    rate = np.dot(ticks-ticks.mean(), times-times.mean()) / np.sum((ticks-ticks.mean())**2)
    return lambda tick: times.mean() + (tick-ticks.mean())*rate


def inverse_lens(uv, lens):
    matrix = np.array(lens["matrix"])
    normal = (uv - matrix[:2, 2]) / matrix.diagonal()[:2]
    xy = normal.copy()
    k1, k2, p1, p2, k3 = lens["distortion"]
    for _ in range(12):
        x, y = xy.T
        r2 = x*x + y*y
        scale = 1 + r2*(k1 + r2*(k2 + r2*k3))
        correction = np.column_stack([2*p1*x*y+p2*(r2+2*x*x), p1*(r2+2*y*y)+2*p2*x*y])
        xy = (normal-correction) / scale[:, None]
    return xy


def pose(lens):
    """DLT initializes the extrinsics, then orthogonal Procrustes fits surveyed rays."""
    xyz = np.array(lens["world"])
    xy = inverse_lens(np.array(lens["pixels"]), lens)
    points = np.column_stack([xyz, np.ones(len(xyz))])
    zeros = np.zeros_like(points)
    u = np.column_stack([points, zeros, -xy[:, 0, None]*points])
    v = np.column_stack([zeros, points, -xy[:, 1, None]*points])
    matrix = np.linalg.svd(np.vstack([u, v]))[2][-1].reshape(3, 4)
    matrix /= np.cbrt(np.linalg.det(matrix[:, :3]))
    rays = np.column_stack([xy, np.ones(len(xy))])
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    for _ in range(60):
        estimate = points @ matrix.T
        on_ray = rays * np.sum(estimate*rays, axis=1)[:, None]
        left, _, right = np.linalg.svd((on_ray-on_ray.mean(axis=0)).T @ (xyz-xyz.mean(axis=0)))
        rotation = left @ right
        translation = on_ray.mean(axis=0) - rotation @ xyz.mean(axis=0)
        matrix = np.column_stack([rotation, translation])
    return matrix


def reconstruct(uv, lenses, cameras):
    constraints = []
    for pixel, lens, camera in zip(uv, lenses, cameras):
        x, y = inverse_lens(np.array([pixel]), lens)[0]
        constraints.extend([camera[0] - x*camera[2], camera[1] - y*camera[2]])
    system = np.array(constraints)
    return np.linalg.lstsq(system[:, :3], -system[:, 3], rcond=None)[0]


def arc(times, points, radius):
    """Solve the continuous piecewise height fit independently by scalar refinement."""
    t = np.array(times)
    p = np.array(points)
    straight = np.polyfit(t, p[:, :2], 1)
    crossing = -straight[1, 1]/straight[0, 1]

    def loss(bounce):
        d = t - bounce
        h = p[:, 2] + 4.905*d*d - radius
        before = d < 0
        fitted = np.empty(len(t))
        for mask in (before, ~before):
            speed = np.dot(h[mask], d[mask])/np.dot(d[mask], d[mask])
            fitted[mask] = speed*d[mask]
        return np.sum((h-fitted)**2), speed

    initial = t[np.argmin(p[:, 2])]
    start, end = initial-.022, initial+.022
    for _ in range(32):
        a, b = (2*start+end)/3, (start+2*end)/3
        if loss(a)[0] < loss(b)[0]:
            end = b
        else:
            start = a
    bounce = (start+end)/2
    _, rise = loss(bounce)
    return [np.polyval(straight[:, 0], crossing), 0,
            radius + rise*(crossing-bounce) - 4.905*(crossing-bounce)**2]


def independent_rule(case, flight):
    width, top, bail, radius = case["wicket"]
    if case["profile"] == "test-2026":
        top += bail
    x, _, z = flight["target"]
    closest = [np.clip(x, -width, width), np.clip(z, 0, top)]
    separation = math.dist([x, z], closest)
    wicket = "hitting" if separation == 0 else "missing" if separation > radius else "umpire's call"
    side, depth = flight["impact"][:2]
    line = abs(side) <= width
    permitted = not case["attempt"] and side > 0
    distance = depth >= 3 or (depth > 2.5 and flight["pitch"][1]-depth < .4)
    if flight["pitch"][0] < -width or wicket == "missing" or (abs(side)>width+radius and not permitted):
        return wicket, "not out"
    if wicket != "hitting" or (not line and not permitted) or (line and distance):
        return wicket, case["original"]
    return wicket, "out"


def check_marks(capture, result, lenses, cameras):
    """Rebuild the operator marks using the independently fitted camera matrices."""
    times = {}
    locations = {}
    for event in capture.case["observations"]:
        name = event["name"]
        saved = result["events"][name]
        marks = event["marks"]
        seconds = []
        for stream, mark in zip(capture.cameras, marks, strict=True):
            tick = dict(stream["stamps"])[mark[0]]
            seconds.append(time_map(stream)(tick))
        check(abs(seconds[0]-seconds[1]) <= .004, "annotation synchronization")
        times[name] = sum(seconds)/2
        check(abs(times[name]-saved["time"]) < 1e-7, "annotation timestamp")
        locations[name] = reconstruct([mark[1:] for mark in marks], lenses, cameras)
        check(math.dist(locations[name], saved["xyz"]) < .012, "annotation position")
    check(set(times) == set(result["events"]), "missing annotation")
    if not times:
        return None
    kind = capture.case["kind"]
    if kind in ("runout", "stumping"):
        gap = locations["ground"][1]-1.2192
        expected = "review" if abs(gap) <= .015 else "out" if gap > 0 else "not out"
        if abs(times["ground"]-times["break"]) >= .002:
            expected = "review"
    elif kind == "front-foot":
        gap = locations["front-foot"][1]-1.2192
        expected = "review" if abs(gap) <= .015 else "no ball" if gap > 0 else "legal"
    elif kind == "catch":
        delta = times["ground-touch"] - times["control"]
        expected = "review" if abs(delta) <= .0022 else "out" if delta > 0 else "not out"
        if result["sound"]["label"] == "uncertain":
            expected = "review"
    else:
        return None
    check(result["decision"] == expected, "independent event adjudication")
    return expected


def audit(capture, result):
    views = result["tracking"]["views"]
    flight = result["tracking"]["flight"]
    lenses = [stream["calibration"] for stream in capture.cameras]
    cameras = [pose(lens) for lens in lenses]
    for stream, view in zip(capture.cameras, views):
        convert = time_map(stream)
        check(len(view["times"]) == len(stream["stamps"]), "hidden view")
        for (_, tick), time in zip(stream["stamps"], view["times"]):
            check(abs(convert(tick)-time) < 1e-7, "frame time")
    times, points, gaps = [], [], []
    for row in result["tracking"]["rows"]:
        i, j = row["indices"]
        left, right = views[0]["times"][i], views[1]["times"][j]
        check(abs(left-right) <= .004 and abs(row["t"]-(left+right)/2)<1e-7, "pairing")
        if row["ball"] is not None:
            uv = [views[0]["hits"][i][0], views[1]["hits"][j][0]]
            point = reconstruct(uv, lenses, cameras)
            gaps.append(math.dist(row["ball"], point))
            if flight and row["t"] <= flight["impact_time"]+.001:
                points.append(point)
                times.append(row["t"])
    largest = max(gaps, default=0)
    check(largest < .012, "independent position")
    crossing = None
    if flight and flight["projectable"]:
        target = arc(times, points, capture.case["wicket"][3])
        crossing = math.dist(target, flight["target"])
        check(crossing < .018, "independent crossing")
    if result["rules"]:
        wicket, decision = independent_rule(capture.case, flight)
        check(wicket == result["rules"]["wicket"], "wicket zone")
        check(result["decision"] in ("review", decision), "independent decision")
    offsets = []
    for stream, pcm, event in zip(capture.microphones, capture.samples, result["sound"]["events"], strict=True):
        if event["time"] is None:
            continue
        samples = pcm.astype(float)/32768
        onset = np.flatnonzero(np.abs(samples) > .09)
        check(len(onset) > 0, "no raw transient")
        tick = stream["start"] + onset[0]
        time = time_map(stream)(tick) - stream["distance"]/343
        offsets.append(abs(time-event["time"]))
        check(offsets[-1] < .0005, "independent acoustic onset")
    check(result["thermal"]["status"] == "unavailable" if capture.thermal is None else
          result["thermal"]["status"] == "measured", "thermal origin")
    event = check_marks(capture, result, lenses, cameras)
    return dict(max_ray_m=largest, crossing_m=crossing, onset_s=offsets, event_decision=event)
