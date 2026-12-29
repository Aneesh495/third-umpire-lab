import numpy as np
import pytest

from umpire import LabError
from umpire.cli import stereo
from umpire.clock import align, pair
from umpire.geometry import calibrate
from umpire.scene import rig


def test_pixel_to_pitch():
    result = stereo()
    assert np.linalg.norm(np.array(result["center_m"]) - [0, 2, .45]) < .01
    assert result["ray_gap_m"] < .01


def test_dropped_frame():
    assert list(pair([0, .02, .04], [.001, .041])) == [(0, 0), (2, 1)]


def test_clock_offset_and_drift():
    clock = align(10000, [[1000, -.4], [3000, -.2], [5000, 0]])
    assert clock.time(4000) == pytest.approx(-.1)
    with pytest.raises(LabError, match="drift"):
        align(10000, [[1000, -.4], [3000, -.2], [5000, .02]])


def test_bad_lens():
    _, data = rig(0, np.random.default_rng(32))
    data["pixels"][1][1] += 20
    with pytest.raises(LabError, match="reprojection"):
        calibrate(data)
