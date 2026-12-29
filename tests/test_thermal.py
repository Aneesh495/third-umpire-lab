import numpy as np
import pytest

from umpire import LabError
from umpire.thermal import inspect


def test_moving_bat_registration():
    # Exercise the adapter's arithmetic on a unit-test array only.
    frames = np.ones((6, 40, 40))*293
    centers = [[15+i, 20] for i in range(6)]
    frames[4, 22, 20] += 2
    data = dict(sensor="radiometric", units="kelvin", serial="test", calibration_id="unit",
                hz=1000, pulses=[[0, -.06], [60, 0], [100, .04]], ticks=[10, 20, 35, 50, 65, 75],
                frames=frames, bat=centers)
    result = inspect(data, 0)
    assert result["offset_px"] == [1, 2] and result["peak_k"] == 2
    with pytest.raises(LabError, match="calibrated"):
        inspect(dict(data, units="rgb"), 0)
    with pytest.raises(LabError, match="baseline"):
        inspect(data, -.045)
