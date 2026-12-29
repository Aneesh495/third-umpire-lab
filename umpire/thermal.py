"""Radiometric adapter. A local residual is evidence for inspection only."""

import numpy as np

from . import require
from .clock import align


def inspect(data, at):
    if data is None:
        return dict(status="unavailable", reason="No calibrated radiometric stream")
    require(data["sensor"] == "radiometric" and data["units"] == "kelvin" and
            data["serial"] and data["calibration_id"], "THERMAL", "Require a calibrated sensor identity")
    clock = align(data["hz"], data["pulses"])
    frames = np.asarray(data["frames"])
    ticks = np.asarray(data["ticks"])
    require(frames.ndim == 3 and 5 <= len(frames) <= 64 and frames.size <= 4000000
            and len(ticks) == len(frames) and np.all(np.diff(ticks) > 0)
            and np.all((frames >= 230) & (frames < 380)), "THERMAL", "Invalid Kelvin frames or timestamps")
    times = clock.time(ticks) - at
    pre = np.flatnonzero((times >= -.1) & (times < -.005))
    post = np.flatnonzero((times >= .001) & (times <= .04))
    require(len(pre) >= 3 and len(post), "THERMAL", "Missing pre-hit baseline or post-hit frame")
    regions = []
    require(len(data["bat"]) == len(frames), "THERMAL", "Missing bat registration")
    for frame, center in zip(frames, data["bat"]):
        x, y = center
        require(5 <= x < frame.shape[1] - 5 and 5 <= y < frame.shape[0] - 5,
                "THERMAL", "Bat region clipped")
        regions.append(frame[y-5:y+6, x-5:x+6])
    baseline = np.median(np.asarray(regions)[pre], axis=0)
    residual = np.asarray(regions)[post] - baseline
    index, y, x = np.unravel_index(residual.argmax(), residual.shape)
    return dict(status="measured", sensor=data["serial"], calibration=data["calibration_id"],
                baseline_frames=pre.tolist(), frame=int(post[index]), peak_k=float(residual[index, y, x]),
                offset_px=[int(x)-5, int(y)-5], residual_k=residual[index].tolist())
