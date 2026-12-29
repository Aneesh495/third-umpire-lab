"""Fetch the two immutable public inputs to an isolated, bounded directory."""

import argparse
from pathlib import Path
import subprocess

from umpire.storage import digest, read_json, stage
from .audit import check
from .physical import ROOT, GRID_SHA, RIR_SHA
from .thermal_plate import PLATE_NAME, PLATE_SHA, SDK, SDK_FILES


def get(path, url, sha, limit):
    subprocess.run(["curl", "-fsSL", "--retry", "2", "--retry-max-time", "150", "--max-time", "120",
                    "--max-filesize", str(limit), "-o", str(path), url], check=True, timeout=270)
    check(digest(path.read_bytes()) == sha, path.name+" source digest")


def fetch(dest):
    images = read_json((ROOT/"grid-inputs.json").read_bytes())
    with stage(dest) as folder:
        for name, sha in images.items():
            url = f"https://raw.githubusercontent.com/opencv/opencv/{GRID_SHA}/samples/data/{name}"
            get(folder/name, url, sha, 800000)
        url = "https://zenodo.org/api/records/15053008/files/HOMULA-RIR.zip/content"
        get(folder/"HOMULA-updated.zip", url, RIR_SHA, 100000000)
        url = f"https://zenodo.org/api/records/19387597/files/{PLATE_NAME}.zip/content"
        get(folder/"thermal.zip", url, PLATE_SHA, 3000000)
        for name, sha in SDK_FILES.items():
            url = f"https://raw.githubusercontent.com/melexis/mlx90640-library/{SDK}/{name}"
            get(folder/Path(name).name, url, sha, 200000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    fetch(parser.parse_args().destination)
