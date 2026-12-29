"""Build a portable review directory without retaining partial writes."""

from math import isclose
from pathlib import Path

from . import require
from .fixtures import DEMOS, delivery
from .receipt import verify_action
from .review import review
from .storage import LIMIT, digest, encode, pack, read_json, source_hash, stage, unpack


def record(capture, path, source):
    result = review(capture)
    result["source_sha256"] = source
    result["capture_sha256"] = digest(path.read_bytes())
    return result


def build(destination, input_path=None):
    from .webpage import write_page

    source = source_hash()
    inputs = [("import", None)] if input_path else list(DEMOS.items())
    entries = []
    with stage(destination) as pending:
        for name, fixture in inputs:
            path = pending / (name + ".tul")
            if input_path and input_path.suffix == ".json":
                from .recording import load

                capture = load(input_path)
                pack(capture, path)
                capture = unpack(path)
            elif input_path:
                require(input_path.stat().st_size <= LIMIT, "SIZE", "Capture too large")
                path.write_bytes(input_path.read_bytes())
                capture = unpack(path)
            else:
                capture, _ = delivery(*fixture, demo=True)
                pack(capture, path)
            result = record(capture, path, source)
            (pending / (name + ".json")).write_bytes(encode(result))
            entries.append((name, capture, result))
        write_page(pending, entries)
        index = {file.name: digest(file.read_bytes()) for file in pending.iterdir()}
        (pending / "manifest.json").write_bytes(encode(dict(version=1, cases=[e[0] for e in entries],
                                                            source=source, files=index)))
    return dict(directory=str(destination), cases=len(entries), page=str(destination / "review.html"))


def same_measurement(stored, replay):
    """Allow roundoff across BLAS implementations, never a changed schema or policy."""
    if type(stored) is not type(replay):
        return False
    if isinstance(stored, dict):
        return stored.keys() == replay.keys() and all(same_measurement(stored[k], replay[k]) for k in stored)
    if isinstance(stored, list):
        return len(stored) == len(replay) and all(same_measurement(a, b) for a, b in zip(stored, replay))
    if isinstance(stored, float):
        return isclose(stored, replay, abs_tol=1e-10, rel_tol=0)
    return stored == replay


def verify(directory, action=None):
    manifest = read_json((directory / "manifest.json").read_bytes())
    source = source_hash()
    require(manifest["version"] == 1 and manifest["source"] == source, "SOURCE", "Wrong source revision")
    cases = manifest["cases"]
    require(cases in (["import"], list(DEMOS)), "MANIFEST", "Unexpected cases")
    expected = {"review.html", *(name + ext for name in cases for ext in (".json", ".tul"))}
    require(set(manifest["files"]) == expected, "MANIFEST", "Missing or unexpected files")
    for name, checksum in manifest["files"].items():
        require(digest((directory / name).read_bytes()) == checksum, "HASH", "Changed file " + name)
    from .webpage import PROFILES, payload, reference_media, template

    html = (directory/"review.html").read_text()
    prefix, suffix = template().split("@data")
    require(html.startswith(prefix) and html.endswith(suffix), "PLAYER", "Unexpected player code")
    embedded = read_json(html[len(prefix):-len(suffix)])
    require(embedded.keys() == {"cases", "profiles", "credits"} and embedded["profiles"] == PROFILES
            and embedded["credits"] == reference_media() and len(embedded["cases"]) == len(cases),
            "PLAYER", "Unexpected media, profiles or case count")
    actions = 0
    for index, name in enumerate(cases):
        path = directory / (name + ".tul")
        original = read_json((directory / (name + ".json")).read_bytes())
        capture = unpack(path)
        replay = record(capture, path, source)
        require(same_measurement(original, replay), "REPLAY", "Measurements or decision changed")
        require(same_measurement(embedded["cases"][index], payload(name, capture, original)),
                "PLAYER", "Browser evidence changed")
        if action and original["case"]["id"] == action["case"]:
            verify_action(original, action)
            actions += 1
    require(not action or actions == 1, "VERDICT", "No matching case")
    return dict(verified=len(cases), actions=actions, source_sha256=source)
