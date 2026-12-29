import argparse
import json
import sys
from pathlib import Path
from zipfile import BadZipFile

import cv2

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


def action(path, name, choice, reviewer, reason):
    from .receipt import seal
    from .storage import read_json
    from .workstation import verify

    verify(path)
    record = read_json((path / (name + ".json")).read_bytes())
    citations = []
    for view in record["tracking"]["views"]:
        index = view["times"].index(view["impact"])
        citations.append(dict(id=view["id"], frame=view["frames"][index]))
    return seal(record, choice, reviewer, reason, citations)


def main():
    parser = argparse.ArgumentParser(prog="umpire")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("stereo")
    for command in ("demo", "ingest", "verify", "decide"):
        sub = commands.add_parser(command)
        sub.add_argument("directory", type=Path)
        if command == "ingest":
            sub.add_argument("input", type=Path, help="Capture .tul or recording.json with local video and WAV files")
        if command == "verify":
            sub.add_argument("--receipt", type=Path)
        if command == "decide":
            sub.add_argument("case", choices=("borderline", "nick", "doubt", "crease", "blocked", "high", "import"))
            sub.add_argument("choice")
            sub.add_argument("--reviewer", required=True)
            sub.add_argument("--reason", required=True)
    args = parser.parse_args()
    from .storage import read_json
    from .workstation import build, verify

    try:
        if args.command == "stereo":
            result = stereo()
        elif args.command in ("demo", "ingest"):
            result = build(args.directory, getattr(args, "input", None))
        elif args.command == "verify":
            result = verify(args.directory, read_json(args.receipt.read_bytes()) if args.receipt else None)
        else:
            result = action(args.directory, args.case, args.choice, args.reviewer, args.reason)
        print(json.dumps(result, ensure_ascii=False))
    except LabError as error:
        print(json.dumps({"error": error.code, "detail": str(error)}), file=sys.stderr)
        return 2
    except (OSError, BadZipFile, TypeError, KeyError, IndexError, ValueError, OverflowError, cv2.error) as error:
        print(json.dumps({"error": "INPUT", "detail": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
