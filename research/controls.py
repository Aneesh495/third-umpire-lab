"""Modify the captured evidence and reseal ordinary hashes before verification."""

import json
import shutil
import tempfile
from pathlib import Path

from umpire import LabError
from umpire.storage import digest, encode, read_json
from umpire.workstation import verify


def controls(directory):
    output = {}
    for name, case in (("order", "nick"), ("occlusion", "blocked"), ("no_ball", "borderline"),
                       ("thermal", "nick"), ("wicket", "borderline"), ("audio", "nick"), ("player", "borderline")):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "desk"
            shutil.copytree(directory, copy)
            file = copy / (case + ".json")
            record = read_json(file.read_bytes())
            if name == "order":
                record["tracking"]["flight"]["contact"] = "no edge"
                record["case"]["observations"] = [{"name": "pad", "marks": [[27, 200, 200]]*2},
                                                   {"name": "bat", "marks": [[28, 200, 200]]*2}]
            elif name == "occlusion":
                view = record["tracking"]["views"][1]
                view["hits"][view["frames"].index(27)][0] = [100, 90]
                record["tracking"]["flight"]["contact_supported"] = True
            elif name == "no_ball":
                record["case"]["no_ball"] = True
                record["decision"] = "out"
            elif name == "thermal":
                record["thermal"] = {"status": "measured", "sensor": "RGB", "peak_k": 4.}
            elif name == "wicket":
                record["rules"]["wicket"] = "hitting"
                record["decision"] = "out"
            elif name == "audio":
                record["sound"]["events"][0]["time"] += .02
            if name == "player":
                file = copy / "review.html"
                raw = file.read_bytes()
                altered = raw.replace(b'"decision":"not out"', b'"decision":"out"', 1)
                if raw == altered:
                    raise ValueError("Missing player control")
                file.write_bytes(altered)
            else:
                file.write_bytes(encode(record))
            index = copy / "manifest.json"
            manifest = read_json(index.read_bytes())
            manifest["files"][file.name] = digest(file.read_bytes())
            index.write_bytes(encode(manifest))
            try:
                verify(copy)
            except LabError as error:
                if error.code != ("PLAYER" if name == "player" else "REPLAY"):
                    raise
                output[name] = error.code
            else:
                raise ValueError("Verifier accepted " + name)
    return output


if __name__ == "__main__":
    import sys
    print(json.dumps(controls(Path(sys.argv[1]))))
