"""Bounded, content-addressed intake and atomic publication of review directories."""

import hashlib
import json
import os
import struct
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

import cv2
import numpy as np

from . import LabError, require
from .fixtures import Capture
from .review import validate

LIMIT = 100_000_000
PIXELS = 120_000_000


def encode(data):
    return json.dumps(data, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(raw):
    def object_pairs(pairs):
        obj = dict(pairs)
        require(len(pairs) == len(obj), "JSON", "Duplicate keys")
        return obj

    def reject(value):
        raise LabError("JSON", "Non-finite number")

    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=reject)


@contextmanager
def stage(destination):
    """Serialize writers and publish only after all files have been closed."""
    target = Path(destination).absolute()
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.parent / ("." + target.name + ".lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise LabError("BUSY", "Destination is reserved")
    try:
        require(not target.exists() and not target.is_symlink(), "EXISTS", "Choose a new destination")
        with tempfile.TemporaryDirectory(dir=target.parent, prefix=".umpire-") as folder:
            pending = Path(folder) / "review"
            pending.mkdir()
            yield pending
            require(not target.exists() and not target.is_symlink(), "EXISTS", "Destination already exists")
            os.rename(pending, target)
    finally:
        lock.rmdir()


def pack(capture, path):
    meta = dict(case=capture.case, cameras=capture.cameras, microphones=capture.microphones,
                thermal=capture.thermal)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        archive.writestr("capture.json", encode(meta))
        for i, frames in enumerate(capture.frames):
            for j, frame in enumerate(frames):
                ok, data = cv2.imencode(".png", frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
                require(ok, "FRAMES", "Frame compression failed")
                archive.writestr(f"view{i}/{j}.png", data.tobytes())
        for i, samples in enumerate(capture.samples):
            archive.writestr(f"mic{i}.pcm", samples.astype("<i2").tobytes())


def frame(raw, size):
    require(raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR"
            and list(struct.unpack(">II", raw[16:24])) == size and raw[24:26] == bytes([8, 2]),
            "FRAMES", "Expected 8-bit RGB PNG of declared size")
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    require(image is not None and image.shape == (size[1], size[0], 3), "FRAMES", "Bad PNG")
    return image


def unpack(path):
    require(path.stat().st_size <= LIMIT, "SIZE", "Capture too large")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        require(len(names) == len(entries) <= 483 and sum(e.file_size for e in entries) <= LIMIT and
                all(e.compress_type in (0, 8) and not e.flag_bits & 1 for e in entries),
                "ARCHIVE", "Unsupported, oversized or duplicate archive entries")
        require(archive.getinfo("capture.json").file_size <= 4_000_000, "SIZE", "Metadata too large")
        data = read_json(archive.read("capture.json"))
        validate(data["case"])
        cameras, mics = data["cameras"], data["microphones"]
        require(len(cameras) == 2 and len(mics) <= 2, "STREAM", "Expected stereo and up to two microphones")
        identifiers = [s["id"] for s in cameras + mics]
        require(len(set(identifiers)) == len(identifiers) and all(
            isinstance(s, str) and 0 < len(s) <= 32 for s in identifiers), "STREAM", "Invalid stream IDs")
        expected = {"capture.json"}
        pixels = 0
        for i, camera in enumerate(cameras):
            w, h = camera["size"]
            count = len(camera["stamps"])
            require(type(w) is type(h) is int and 32 <= w <= 1920 and 32 <= h <= 1080 and
                    8 <= count <= 240, "SIZE", "Camera size or count exceeds limits")
            pixels += w * h * count
            expected.update(f"view{i}/{j}.png" for j in range(count))
        expected.update(f"mic{i}.pcm" for i in range(len(mics)))
        require(pixels <= PIXELS and names == expected, "STREAM", "Extra, missing or oversized stream")
        frames = [[frame(archive.read(f"view{i}/{j}.png"), camera["size"])
                   for j in range(len(camera["stamps"]))] for i, camera in enumerate(cameras)]
        samples = [np.frombuffer(archive.read(f"mic{i}.pcm"), dtype="<i2") for i in range(len(mics))]
        return Capture(data["case"], cameras, frames, mics, samples, data["thermal"])


def source_hash():
    root = Path(__file__).parent
    files = sorted([*root.glob("*.py"), *root.glob("*.json"), *root.glob("web/*"), *root.glob("media/*")])
    return digest(encode({str(file.relative_to(root)): digest(file.read_bytes()) for file in files}))
