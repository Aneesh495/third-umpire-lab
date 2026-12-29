from fractions import Fraction
import wave

import av
import pytest

from umpire import LabError
from umpire.fixtures import DEMOS, delivery
from umpire.recording import load
from umpire.storage import digest, encode, read_json, unpack
from umpire.workstation import build, verify


def write_clip(path, frames, ticks):
    with av.open(str(path), mode="w") as output:
        track = output.add_stream("ffv1", rate=60)
        track.width, track.height = 640, 360
        track.pix_fmt = "bgr0"
        track.time_base = Fraction(1, 1000)
        track.codec_context.time_base = Fraction(1, 1000)
        for frame, t in zip(frames, ticks, strict=True):
            image = av.VideoFrame.from_ndarray(frame, format="bgr24")
            image.pts = round((t - ticks[0]) / 1000)
            image.time_base = Fraction(1, 1000)
            output.mux(track.encode(image))
        output.mux(track.encode())


def bundle(directory):
    capture, _ = delivery(*DEMOS["nick"], demo=True)
    for camera, images in zip(capture.cameras, capture.frames):
        ids, ticks = zip(*camera.pop("stamps"))
        camera.update(first_tick=ticks[0], frame_ids=ids, file=camera["id"]+".mkv")
        write_clip(directory/camera["file"], images, ticks)
    for mic, samples in zip(capture.microphones, capture.samples):
        mic["file"] = mic["id"]+".wav"
        with wave.open(str(directory/mic["file"]), "wb") as output:
            output.setparams((1, 2, mic["hz"], len(samples), "NONE", ""))
            output.writeframes(samples.tobytes())
    path = directory/"recording.json"
    path.write_bytes(encode(dict(version=1, case=capture.case, cameras=capture.cameras,
                                 microphones=capture.microphones)))
    return path


def test_variable_rate_recording(tmp_path):
    path = bundle(tmp_path)
    desk = tmp_path/"review"
    build(desk, path)
    assert verify(desk)["verified"] == 1
    result = read_json((desk/"import.json").read_bytes())
    assert result["decision"] == "edge"
    capture = unpack(desk/"import.tul")
    stream = capture.cameras[0]
    assert stream["recording_sha256"] == digest((tmp_path/"square.mkv").read_bytes())
    ticks = [t for _, t in stream["stamps"]]
    assert len(set(b-a for a, b in zip(ticks, ticks[1:]))) > 2
    assert len(result["tracking"]["views"][0]["missing"]) == 1


def test_bad_recording_is_atomic(tmp_path):
    path = bundle(tmp_path)
    meta = read_json(path.read_bytes())
    meta["cameras"][1]["frame_ids"].pop()
    path.write_bytes(encode(meta))
    with pytest.raises(LabError, match="frame"):
        build(tmp_path/"review", path)
    assert not (tmp_path/"review").exists()
    meta["cameras"][0]["file"] = "../other.mkv"
    path.write_bytes(encode(meta))
    with pytest.raises(LabError, match="beside"):
        load(path)
