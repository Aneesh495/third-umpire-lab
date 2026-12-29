import numpy as np

from umpire.fixtures import DEMOS, delivery
from umpire.track import track


def test_stereo_flight():
    capture, truth = delivery(*DEMOS["borderline"], demo=True)
    result = track(capture)
    flight = result["flight"]
    assert abs(flight["model"]["bounce"] - truth["bounce"]) < .003
    assert np.linalg.norm(np.subtract(flight["target"], truth["target"])) < .01
    assert all(len(v["missing"]) == 1 for v in result["views"])
    assert flight["contact"] == "no edge"


def test_bat_and_occlusion():
    nick, _ = delivery(*DEMOS["nick"], demo=True)
    assert track(nick)["flight"]["contact"] == "edge"
    blocked, _ = delivery(*DEMOS["blocked"], demo=True)
    result = track(blocked)
    flight = result["flight"]
    assert any(a < flight["impact_time"] < b for a, b in result["occlusion_intervals_s"])
    assert not flight["contact_supported"] and not flight["projectable"]
