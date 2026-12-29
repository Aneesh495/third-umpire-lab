"""Import synchronized recordings without guessing timestamps from nominal FPS."""

from io import BytesIO
from pathlib import Path
import wave

import numpy as np

from . import LabError, require
from .fixtures import Capture
from .review import validate
from .storage import LIMIT, PIXELS, digest, read_json


def video(raw, stream):
    try:
        import av
    except ImportError as error:
        raise LabError("DECODER", "Install third-umpire-lab[video] for recorded video") from error

    frames, stamps = [], []
    first_tick = stream.pop("first_tick")
    ids = stream.pop("frame_ids")
    require(type(first_tick) is int and 8 <= len(ids) <= 240, "FRAMES", "Bad first tick or frame count")
    with av.open(BytesIO(raw), options={"threads": "1"}) as container:
        require(len(container.streams.video) == 1, "VIDEO", "Expected one video track per file")
        track = container.streams.video[0]
        track.codec_context.thread_count = 1
        start = None
        for index, image in enumerate(container.decode(track)):
            require(index < len(ids) and image.pts is not None and image.time_base is not None,
                    "VIDEO", "Unexpected frame or missing presentation timestamp")
            require([image.width, image.height] == stream["size"], "VIDEO", "Frame size changed")
            pts = image.pts * image.time_base
            if start is None:
                start = pts
            tick = first_tick + round((pts - start) * stream["hz"])
            require(not stamps or tick > stamps[-1][1], "VIDEO", "Presentation ticks must increase")
            stamps.append([ids[index], tick])
            frames.append(image.to_ndarray(format="bgr24"))
    require(len(frames) == len(ids), "VIDEO", "Recorded frame count disagrees with the device log")
    stream["stamps"] = stamps
    return frames


def microphone(raw, stream):
    with wave.open(BytesIO(raw), "rb") as reader:
        require(reader.getnchannels() == 1 and reader.getsampwidth() == 2 and
                reader.getframerate() == stream["hz"], "WAV", "Expected mono 16-bit PCM at the declared rate")
        count = reader.getnframes()
        require(256 <= count <= 96000, "WAV", "Sample count outside supported range")
        samples = np.frombuffer(reader.readframes(count), dtype="<i2")
        require(len(samples) == count, "WAV", "Short recording")
        stream["count"] = count
        return samples


def load(path):
    """Read one local bundle and bind the imported recording bytes to its receipt."""
    require(path.stat().st_size <= 4_000_000, "SIZE", "Recording manifest too large")
    meta = read_json(path.read_bytes())
    require(meta["version"] == 1 and type(meta["version"]) is int, "VERSION", "Expected recording v1")
    case, cameras, microphones = meta["case"], meta["cameras"], meta["microphones"]
    validate(case)
    require(len(cameras) == 2 and len(microphones) <= 2, "STREAM", "Expected two cameras and up to two mics")
    used = set()
    budget = LIMIT
    pixels = 0
    for stream in cameras:
        width, height = stream["size"]
        require(type(width) is type(height) is int and 32 <= width <= 1920 and 32 <= height <= 1080,
                "SIZE", "Unsupported video dimensions")
        pixels += width * height * len(stream["frame_ids"])
    require(pixels <= PIXELS, "SIZE", "Too many decoded pixels")

    def source(stream):
        nonlocal budget
        name = stream.pop("file")
        path_in = path.parent / name
        require(Path(name).name == name and not path_in.is_symlink() and path_in.is_file()
                and name not in used, "STREAM", "Provide distinct recordings beside the manifest")
        used.add(name)
        require(0 < path_in.stat().st_size <= budget, "SIZE", "Recording exceeds input budget")
        with path_in.open("rb") as handle:
            raw = handle.read(budget + 1)
        budget -= len(raw)
        require(budget >= 0, "SIZE", "Recording exceeds input budget")
        stream["recording_sha256"] = digest(raw)
        return raw

    try:
        frames = [video(source(s), s) for s in cameras]
        samples = [microphone(source(s), s) for s in microphones]
    except (wave.Error, EOFError, OSError) as error:
        raise LabError("DECODE", "Recording could not be decoded") from error
    return Capture(case, cameras, frames, microphones, samples, meta.get("thermal"))
