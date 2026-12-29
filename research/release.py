"""Build preview assets from a checked-out commit and a completed campaign."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from umpire.storage import digest, read_json, source_hash, stage
from umpire.workstation import verify

from .audit import check
from .campaign import research_hash


def archive(path, roots):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for root in roots:
            for file in sorted(root.rglob("*")):
                if file.is_file():
                    output.write(file, file.relative_to(root.parent))


def build(out, revision):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    check(head == revision and not subprocess.check_output(["git", "status", "--porcelain"]), "Dirty source")
    metadata = read_json((out/"study/run.json").read_bytes())
    metrics = read_json((out/"study/summary.json").read_bytes())
    check(metadata["revision"] == revision and metadata["source"] == source_hash(), "Wrong revision")
    check(metadata["campaign_source"] == research_hash(), "Wrong campaign source")
    check(metrics["cases"] == 360 and metrics["origin"] == "generated", "Incomplete study")
    physical = read_json((out/"study/physical.json").read_bytes())
    check(physical["source_sha256"] == metadata["source"] and
          physical["research_sha256"] == metadata["campaign_source"], "Physical source mismatch")
    check(physical["physical_grid"]["right_error_px"]["n"] == 216 and
          physical["thermal_plate"]["error_k"]["n"] == 420 and
          len(physical["room_responses"]["results"]) == 4, "Incomplete physical measurements")
    controls = read_json((out/"controls.json").read_bytes())
    check(controls.get("player") == "PLAYER" and len(controls) == 7 and
          all(v == "REPLAY" for k,v in controls.items() if k != "player"), "Negative controls")
    receipts = list((out/"browser").glob("*.receipt.json"))
    check(len(receipts) == 4, "Browser actions")
    for path in receipts:
        verify(out/"desk", read_json(path.read_bytes()))
    with stage(out/"release") as target:
        subprocess.run([sys.executable, "-m", "build", "--wheel", "--no-isolation", "-o", str(target)],
                       check=True, timeout=60)
        wheel, = target.glob("*.whl")
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            subprocess.run([sys.executable, "-m", "venv", str(temp/"env")], check=True, timeout=60)
            python = temp/"env/bin/python"
            subprocess.run([python, "-m", "pip", "install", "--no-cache-dir", wheel.resolve()],
                           check=True, cwd=temp, timeout=150)
            binary = temp/"env/bin/umpire"
            subprocess.run([binary, "verify", (out/"desk").resolve()], cwd=temp, check=True, timeout=60)
            subprocess.run([binary, "ingest", "sample", (out/"desk/nick.tul").resolve()],
                           cwd=temp, check=True, timeout=60)
            subprocess.run([binary, "verify", "sample"], cwd=temp, check=True, timeout=60)
            check(subprocess.run([binary, "demo", "sample"], cwd=temp, timeout=60).returncode == 2,
                  "Duplicate destination accepted")
        archive(target/"workstation.zip", [out/"desk"])
        archive(target/"measurements.zip", [out/"study", out/"browser", Path("docs/practice")])
        for name in ("points.json", "controls.json"):
            shutil.copyfile(out/name, target/name)
        notes = Path("RELEASE.md").read_text().replace("SOURCE_REVISION",revision)
        (target/"RELEASE.md").write_text(notes)
        hashes = [f"{digest(file.read_bytes())}  {file.name}" for file in sorted(target.iterdir())]
        (target/"SHA256SUMS").write_text("\n".join(hashes)+"\n")
        print(json.dumps(dict(revision=revision, assets=len(hashes), source=metadata["source"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("revision")
    args = parser.parse_args()
    build(args.out, args.revision)
