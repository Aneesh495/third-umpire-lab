"""Offline player. Only the original PNGs and PCM in the capture are authoritative."""

import base64
from pathlib import Path

import cv2
import numpy as np

from .clock import align
from .points import track
from .rules import PROFILES
from .storage import digest, encode, read_json

ROOT = Path(__file__).parent


def payload(name, capture, result):
    frames = []
    for stream in capture.frames:
        previews = []
        for image in stream:
            if image.shape[1] > 960:
                image = cv2.resize(image, (960, round(960 * image.shape[0] / image.shape[1])))
            ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
            if not ok:
                raise ValueError("Could not render preview")
            previews.append(base64.b64encode(jpg).decode())
        frames.append(previews)
    audio = []
    for stream, samples in zip(capture.microphones, capture.samples):
        clock = align(stream["hz"], stream["pulses"])
        bins = np.array_split(samples, 600)
        audio.append(dict(pcm=base64.b64encode(samples.astype("<i2").tobytes()).decode(),
                          hz=stream["hz"], start=clock.time(stream["start"]) - stream["distance"] / 343,
                          length=len(samples) * clock.rate, name=stream["id"],
                          peaks=[int(np.max(abs(chunk.astype(int)))) if len(chunk) else 0 for chunk in bins]))
    return dict(name=name, result=result, frames=frames, audio=audio, cameras=capture.cameras,
                hash=digest(encode(result)))


def write_page(directory, entries):
    media = ROOT / "media"
    credits = read_json((media / "credits.json").read_bytes())
    model = read_json((ROOT/"point-model.json").read_bytes())
    for clip in credits["clips"]:
        clip["points"] = track(clip["name"], model)
        data = (media / (clip["name"] + ".webm")).read_bytes()
        if digest(data) != clip["sha256"]:
            raise ValueError("Media hash mismatch")
        clip["video"] = base64.b64encode(data).decode()
    data = dict(cases=[payload(*entry) for entry in entries], profiles=PROFILES, credits=credits)
    web = ROOT / "web"
    html = (web / "index.html").read_text()
    for name in ("style.css", "rules.js", "player.js"):
        html = html.replace("@" + name, (web / name).read_text())
    html = html.replace("@data", encode(data).decode().replace("<", "\\u003c"))
    (directory / "review.html").write_text(html)
