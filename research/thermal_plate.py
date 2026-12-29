"""Calibrate against a physical FLUKE plate without combining unrelated subpages."""

import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

import numpy as np

from umpire.storage import digest
from .audit import check
from .campaign import distribution

SDK = "f6be7ca1d4a55146b705f3d347f84b773b29cc86"
SDK_FILES = {
    "functions/MLX90640_API.c": "2c896fdd60e59f10d40c51f0b01256c400a46165b58a563af2b025068a4b075f",
    "headers/MLX90640_API.h": "6cf506c4b199d547f0d41cfa280456c34c91e2c0b7927900cd901f07e14467d6",
    "headers/MLX90640_I2C_Driver.h": "9def89b1b656850a11fc24f8e1b93b33e0237ec969e44870b30d41bad19d79d3",
}
PLATE_SHA = "297b1480daa3ebaf53b724d2ea49b6fd6c9e27f07d1c38a1a6d71b284c6cf369"
PLATE_NAME = "nature-commseng-uncertainty-sensor-outputs-a082d70-mlx90640-experimental-measurements"


def readings(directory):
    path = directory/"thermal.zip"
    check(digest(path.read_bytes()) == PLATE_SHA, "Plate archive changed")
    with zipfile.ZipFile(path) as archive:
        table = archive.read(PLATE_NAME+"/dataset.csv")
    rows = list(csv.reader(StringIO(table.decode())))
    check(len(rows) == 420, "Unexpected number of thermal subpages")
    records = []
    packets = bytearray()
    for target, ambient, eeprom, frame in rows:
        ee, pixels = json.loads(eeprom), json.loads(frame)
        check(len(ee) == len(pixels) == 834 and pixels[-1] in (0, 1), "Sensor packet")
        packets.extend(np.asarray(ee+pixels, dtype="<u2").tobytes())
        packets.extend(np.asarray(float(ambient), dtype="<f4").tobytes())
        records.append(dict(sensor=ee[7:10], target_c=float(target), ambient_c=float(ambient),
                            page=pixels[-1]))
    return records, packets


def convert(directory, packets):
    for name, sha in SDK_FILES.items():
        check(digest((directory/Path(name).name).read_bytes()) == sha, "SDK hash mismatch")
    with tempfile.TemporaryDirectory() as temp:
        tool = Path(temp)/"read"
        wrapper = Path(__file__).with_name("thermometer.c")
        subprocess.run(["cc", "-std=c11", "-O2", "-I", str(directory), str(wrapper),
                        str(directory/"MLX90640_API.c"), "-lm", "-o", str(tool)], check=True, timeout=30)
        result = subprocess.run([tool], input=packets, capture_output=True, timeout=20, check=True)
    return np.frombuffer(result.stdout, dtype="<f4").reshape(420, 24, 32)


def calibrate(directory):
    records, packets = readings(directory)
    data = convert(directory, packets)
    for record, frame in zip(records, data, strict=True):
        valid = frame[np.isfinite(frame)]
        check(len(valid) in (383, 384), "Unexpected number of valid thermal pixels")
        # Only the active subpage has measurements. Never substitute zero for a missing pixel.
        value = float(np.median(valid))
        record.update(valid_pixels=len(valid), median_c=value,
                      absolute_error_k=abs(value-record["target_c"]))
    sensors = sorted({tuple(row["sensor"]) for row in records})
    check(len(sensors) == 4, "Missing sensor")
    for sensor in sensors:
        selected = [r for r in records if tuple(r["sensor"]) == sensor]
        check(len(selected) == 105 and all(sum(r["target_c"] == t for r in selected) == 5
                                          for t in range(10, 111, 5)), "Incomplete plate sweep")
    return dict(origin="physical calibration plate", zenodo=19387597, archive_sha256=PLATE_SHA,
                sdk_revision=SDK, sdk_files=SDK_FILES, emissivity=.95, reflected_temperature="ambient",
                sensors=len(sensors), rows=records, error_k=distribution([r["absolute_error_k"] for r in records]))
