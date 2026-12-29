"""Labelled miniature deliveries. The analysis pipeline receives only the capture."""

from dataclasses import dataclass

import cv2
import numpy as np

from .scene import BAIL, CREASE, HALF, RADIUS, TOP, background, render, rig

GROUPS = ("lbw", "edge", "no-edge", "near-line", "runout", "occluded",
          "catch", "stumping", "front-foot", "missing-mic", "high", "echo")
DEMOS = {"borderline": ("near-line", 9101), "nick": ("edge", 9102),
         "doubt": ("echo", 9103), "crease": ("runout", 9104),
         "blocked": ("occluded", 9105), "high": ("high", 9106)}
SAMPLE_RATE = 48000


@dataclass
class Capture:
    case: dict
    cameras: list
    frames: list
    microphones: list
    samples: list
    thermal: dict | None = None


def clock(rng, hz):
    rate = (1 + rng.uniform(-90, 90) * 1e-6) / hz
    offset = -rng.uniform(.72, .89)
    ticks = np.rint((np.array([-.6, -.4, -.2, .1, .25]) - offset) / rate).astype(int)
    markers = [[int(t), round(offset + rate * t + rng.normal(0, .000018), 8)] for t in ticks]
    return dict(hz=hz, pulses=markers), rate, offset


def audio(rng, kind, at):
    metadata, samples, truth = [], [], []
    for i, distance in enumerate((1.7, 2.4)):
        stream, rate, offset = clock(rng, SAMPLE_RATE)
        start = round((-.075 - offset) / rate)
        trace = rng.normal(0, .009, 7200)
        arrival = round((at + distance / 343 - offset) / rate) - start
        t = np.arange(960) * rate
        frequency = {"bat": 4400, "pad": 1050, "foot": 480, "echo": 3950, "quiet": 0}[kind]
        frequency *= rng.uniform(.7, 1.3)
        if kind != "quiet":
            decay = {"bat": .003, "pad": .006, "foot": .012, "echo": .004}[kind]
            impulse = np.sin(2 * np.pi * frequency * t) + .4 * np.sin(2 * np.pi * 1.62 * frequency * t)
            impulse *= np.exp(-t / decay) * rng.uniform(.18, .49)
            trace[arrival:arrival + len(t)] += impulse
            reflection = arrival + round(.008 / rate)
            trace[reflection:reflection + len(t)] += .37 * impulse
        pcm = np.round(np.clip(trace, -1, 1) * 32767).astype("<i2")
        stream.update(id=f"mic-{i+1}", start=start, distance=distance, count=len(pcm))
        metadata.append(stream)
        samples.append(pcm)
        truth.append(offset + (start + arrival) * rate - distance / 343)
    return metadata, samples, truth


def delivery(group, seed, demo=False):
    rng = np.random.default_rng(seed)
    kind = group if group in ("lbw", "runout", "catch", "stumping", "front-foot") else "edge"
    if group in ("near-line", "high", "occluded"):
        kind = "lbw"
    block = seed if demo else seed // len(GROUPS)
    profile = "cup-2024" if block % 2 else "test-2026"
    original = "not out" if block % 3 else "out"
    if demo:
        original = "not out"
    case = dict(version=1, id=f"{group}-{seed}", origin="generated", kind=kind, profile=profile,
                original=original, attempt=True, keeper=True, attempt_run=False, no_ball=False,
                wicket=[HALF, TOP, BAIL, RADIUS], observations=[])
    impact_y = rng.uniform(1.35, 1.72)
    velocity = rng.uniform(9.1, 11.3)
    bounce = -rng.uniform(.245, .288)
    travel = impact_y / velocity
    target_z = rng.uniform(.49, .64)
    target_x = rng.uniform(-.17, .17)
    if group == "near-line":
        target_x = .132 if demo else rng.uniform(.10, .165)
    if group == "high":
        target_z = .718 if demo else rng.uniform(.69, .76)
        target_x = .025
    if group == "occluded":
        target_x = .04
    slope = rng.uniform(-.23, .23)
    pitch_x = target_x + slope * (bounce - travel)
    if group in ("near-line", "high") or demo:
        pitch_x = 0.
        slope = target_x / (travel - bounce)
    rise = (target_z - RADIUS) / (travel - bounce) + 4.905 * (travel - bounce)
    incoming = rise / .73
    sound = "bat" if group in ("edge", "catch") else "pad"
    if group == "no-edge":
        sound = ["foot", "pad", "quiet"][(seed // len(GROUPS)) % 3]
    if group == "echo":
        sound = "echo"
    strike = rng.uniform(-.0015, .0015) if sound != "foot" else .012
    if group == "echo":
        strike = .004
    if group == "missing-mic":
        sound = "bat" if block % 2 else "pad"
    edge = sound == "bat"

    def position(time):
        delta = time - bounce
        y = impact_y - velocity * time
        z = RADIUS + (rise if delta >= 0 else -incoming) * delta - 4.905 * delta**2
        x = pitch_x + slope * delta
        if time > 0:
            x += (4. if edge else -1.3) * time
            y += 6 * time
            z += (1. if edge else -2) * time
        return [x, y, z]

    impact = position(0)
    bat = np.array(impact) + [(.038 if edge else .082 if group == "echo" else .28), 0, 0]
    marks = {}
    if group in ("runout", "stumping"):
        marks["break"] = (27, [0, 0, TOP + BAIL])
        gap = .006 if block % 5 == 0 else rng.choice([-.11, .09])
        marks["ground"] = (27, [.3, CREASE + gap, 0])
    if group == "front-foot":
        gap = .005 if block % 5 == 0 else rng.choice([-.09, .12])
        marks["front-foot"] = (27, [-.35, CREASE + gap, 0])
        case["no_ball"] = bool(gap > .015)
    if group == "catch":
        marks["control"] = (31, [.25, .85, .55])
        marks["ground-touch"] = (32 if (seed // len(GROUPS)) % 2 else 30, [.25, .85, .036])
    case["observations"] = [dict(name=name, marks=[]) for name in marks]
    cameras, frames, truth = [], [], []
    for index in range(2):
        camera, calibration = rig(index, rng)
        stream, rate, offset = clock(rng, 1000000)
        images, stamps, times, positions = [], [], [], []
        dropped = int(rng.integers(2, 22))
        base = background(camera)
        for frame in range(35):
            if frame == dropped:
                continue
            t = (frame - 27) / 60 + rng.uniform(-.00055, .00055)
            if frame == 27:
                t = 0.
            tick = round((t - offset) / rate)
            point = position(t)
            visible = not (index == 1 and group == "occluded" and 19 <= frame <= 28)
            image = render(camera, base, point if visible else [3, 3, 4], bat)
            for observation in case["observations"]:
                number, xyz = marks[observation["name"]]
                if frame == number:
                    uv = camera.project([xyz])[0]
                    cv2.drawMarker(image, tuple(uv.round().astype(int)), (40, 245, 255),
                                   cv2.MARKER_CROSS, 13, 2)
                    observation["marks"].append([frame, *uv.tolist()])
            stamps.append([frame, tick])
            images.append(image)
            times.append(t)
            positions.append(point)
        stream.update(id=("square", "bowler")[index], calibration=calibration, stamps=stamps,
                      impact=27, size=[640, 360])
        cameras.append(stream)
        frames.append(images)
        grid = [[x, y, z] for x in (-.4, .4) for y in (.6, 2.3, 5.1) for z in (.2, .8)]
        stream["check_grid"] = dict(world=grid, pixels=camera.project(grid).tolist())
        stream["check_mark"] = [round((-.134 - offset) / rate), -.134]
        truth.append(dict(times=times, positions=positions, grid=grid, pixels=camera.project(grid).tolist(),
                          check_tick=round((-.134 - offset) / rate), check_time=-.134))
    mics, samples, arrivals = audio(rng, sound, strike)
    if group == "missing-mic":
        mics.pop()
        samples.pop()
        arrivals.pop()
    truth = dict(group=group, cameras=truth, target=[target_x, 0, target_z], bounce=bounce,
                 impact=impact, sound=sound, edge=edge, arrivals=arrivals, strike=strike, marks=marks)
    return Capture(case, cameras, frames, mics, samples), truth
