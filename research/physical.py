"""Physical calibration checks on fixed public survey images and room responses.

Neither source is a cricket delivery. The checkerboard pitch is one grid unit.
The microphone comparison uses relative arrival time to avoid assuming a
known emission timestamp in a deconvolved room impulse response.
"""

import argparse
from io import BytesIO
from pathlib import Path
import zipfile
import platform
import sys

import av
import cv2
import numpy as np

from umpire.geometry import Camera, intersect
from umpire.sound import transient
from umpire.storage import digest, encode, read_json, source_hash

from .audit import check
from .campaign import distribution, research_hash
from .thermal_plate import calibrate

ROOT = Path(__file__).parent
GRID_SHA = "49486f61fb25722cbcf586b7f4320921d46fb38e"
RIR_SHA = "180bb5b75239b0819286620843198eaa1a92f79c709f62629c4e80cb60fcc763"
FIT = (1, 4, 7, 8, 11, 12, 14)
HOLDOUT = (3, 6, 9, 13)
SIZE = (640, 480)
PATTERN = (9, 6)


def read_board(directory):
    cv2.ocl.setUseOpenCL(False)
    images = read_json((ROOT/"grid-inputs.json").read_bytes())
    views = {}
    for name, sha in images.items():
        raw = (directory/name).read_bytes()
        check(digest(raw) == sha, name + " changed")
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
        check(image.shape == SIZE[::-1], "unexpected image shape")
        flags = cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY
        ok, corners = cv2.findChessboardCornersSB(image, PATTERN, flags=flags)
        views[name] = corners.reshape(-1, 2) if ok else None
    return views


def stereo(views):
    board = np.zeros((54, 3), np.float32)
    board[:, :2] = np.mgrid[0:9, 0:6].T.reshape(-1, 2)
    points = {i: [views[f"{side}{i:02}.jpg"] for side in ("left", "right")] for i in (*FIT, *HOLDOUT)}
    check(all(p is not None for pair in points.values() for p in pair), "Missing grid corners")
    left, right = zip(*(points[i] for i in FIT))
    world = [board]*len(FIT)
    _, k1, d1, _, _ = cv2.calibrateCamera(world, left, SIZE, None, None)
    _, k2, d2, _, _ = cv2.calibrateCamera(world, right, SIZE, None, None)
    rms, k1, d1, k2, d2, rotation, translation, _, _ = cv2.stereoCalibrate(
        world, left, right, k1, d1, k2, d2, SIZE, flags=cv2.CALIB_FIX_INTRINSIC)
    cams = [Camera(k1, d1, np.zeros(3), np.zeros(3), 0),
            Camera(k2, d2, cv2.Rodrigues(rotation)[0], translation, 0)]
    rows = []
    for i in HOLDOUT:
        uv, vw = points[i]
        centers, gaps = zip(*(intersect(*cams, a, b) for a, b in zip(uv, vw)))
        centers = np.array(centers)
        # Fit a pose from the left view only, then predict pixels in the other camera.
        ok, r, t = cv2.solvePnP(board, uv, k1, d1)
        check(ok, "holdout pose")
        world_in_left = board @ cv2.Rodrigues(r)[0].T + t.ravel()
        error = np.linalg.norm(cams[1].project(world_in_left) - vw, axis=1)
        grid = centers.reshape(6, 9, 3)
        spans = [np.linalg.norm(np.diff(grid, axis=k), axis=2).ravel() for k in (0, 1)]
        pitch_error = abs(np.concatenate(spans)-1)
        rows.append(dict(pair=i, left=uv.tolist(), right=vw.tolist(), centers=centers.tolist(),
                         right_error_px=error.tolist(), ray_gap=list(gaps), pitch_error=pitch_error.tolist()))
    return dict(origin="photographed checkerboard", source=GRID_SHA, fit=FIT, held_out=HOLDOUT,
                missed=[name for name, corners in views.items() if corners is None],
                fit_rms_px=rms, lens=[dict(matrix=c.matrix.tolist(), distortion=c.distortion.tolist(),
                r=c.rotation.tolist(), t=c.translation.tolist()) for c in cams],
                rows=rows, right_error_px=distribution([v for r in rows for v in r["right_error_px"]]),
                pitch_error_squares=distribution([v for r in rows for v in r["pitch_error"]]))


def rir_data(path):
    raw = path.read_bytes()
    check(digest(raw) == RIR_SHA, "HOMULA archive changed")
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        root = "HOMULA-RIR/"
        coords = np.loadtxt(BytesIO(archive.read(root+"ula/pos-ULA.csv")), delimiter=",", skiprows=1)
        sources = np.loadtxt(BytesIO(archive.read(root+"pos-sources.csv")), delimiter=",", skiprows=1)
        for index in range(2):
            name = root+f"ula/rir-S{index+1}-ULA.wav"
            with av.open(BytesIO(archive.read(name))) as audio:
                stream = audio.streams.audio[0]
                check(stream.rate == 48000 and stream.channels == 64, "Unexpected array format")
                signals = np.vstack([f.to_ndarray().reshape(-1, 64) for f in audio.decode(audio=0)])
            check(signals.shape == (48000, 64), "Unexpected signal length")
            yield index, sources[index], coords, signals


def impulses(index, source, coords, signals, gain):
    dist = np.linalg.norm(coords-source, axis=1)
    # The prefix gives the production detector a quiet pre-window. Its common
    # offset cancels in the paired differences. No video marker is asserted.
    pcm = np.zeros((7200, 64), dtype=np.int16)
    pcm[2400:] = np.round(np.clip(signals[:4800]*gain, -1, 1)*32767).astype(np.int16)
    channels = []
    for i, distance in enumerate(dist):
        stream = dict(id=f"mic-{i}", hz=48000, start=0, count=len(pcm), distance=float(distance),
                      pulses=[[0, -.05], [2400, 0.], [4800, .05]])
        event, _ = transient(stream, pcm[:, i], 0.)
        channels.append(dict(channel=i, distance_m=float(distance), index=event.get("index"),
                             time_s=event["time"], peak=event["peak"]))
    delays = []
    for a in channels:
        for b in channels[a["channel"]+1:]:
            if a["time_s"] is not None and b["time_s"] is not None:
                delays.append(abs(a["time_s"]-b["time_s"])*1000)
    return dict(source=index+1, gain=gain, channels=channels, paired_error_ms=distribution(delays),
                detected=sum(c["time_s"] is not None for c in channels))


def measure(directory):
    cameras = stereo(read_board(directory))
    audio = []
    for args in rir_data(directory/"HOMULA-updated.zip"):
        for gain in (1, 4):
            audio.append(impulses(*args, gain))
    return dict(version=1, source_sha256=source_hash(), research_sha256=research_hash(),
                platform=platform.platform(), python=sys.version.split()[0], opencv=cv2.__version__,
                numpy=np.__version__, av=av.__version__,
                thermal_plate=calibrate(directory), physical_grid=cameras, room_responses=dict(origin="measured impulse response",
                zenodo=15053008, sha256=RIR_SHA, results=audio))


def verify(directory, path):
    from .verify import compare

    saved = read_json(path.read_bytes())
    current = read_json(encode(measure(directory)))
    compare(current, saved)
    print("Verified physical grid, room impulses and reference plate")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.directory, args.output)
        sys.exit(0)
    result = measure(args.directory)
    with args.output.open("xb") as output:
        output.write(encode(result))
    print(result["physical_grid"]["right_error_px"], result["physical_grid"]["pitch_error_squares"])
    print("Reference plate", result["thermal_plate"]["error_k"])
    for row in result["room_responses"]["results"]:
        print(row["source"], row["gain"], row["detected"], row["paired_error_ms"])
