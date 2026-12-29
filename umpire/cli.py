import argparse
import json
import sys

import numpy as np

from . import LabError
from .geometry import calibrate, intersect
from .scene import background, detect, render, rig


def stereo():
    rng = np.random.default_rng(32)
    observations = []
    for index in range(2):
        camera, data = rig(index, rng)
        frame = render(camera, background(camera), [0, 2, .45], [.35, 1.5, .4])
        observations.append((calibrate(data), detect(frame)[0]))
    (a, first), (b, second) = observations
    point, gap = intersect(a, b, first, second)
    return {"origin": "generated", "center_m": point.tolist(), "ray_gap_m": gap}


def main():
    parser = argparse.ArgumentParser(prog="umpire")
    parser.add_argument("command", choices=["stereo"])
    parser.parse_args()
    try:
        print(json.dumps(stereo()))
    except LabError as error:
        print(json.dumps({"error": error.code, "detail": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
