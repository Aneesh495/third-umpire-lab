import pytest

from umpire import LabError
from umpire.fixtures import DEMOS, delivery
from umpire.review import review
from umpire.thermal import inspect


@pytest.mark.parametrize("name,decision", [("borderline", "not out"), ("nick", "edge"),
                                          ("doubt", "review"), ("blocked", "review")])
def test_demo(name, decision):
    capture, _ = delivery(*DEMOS[name], demo=True)
    result = review(capture)
    assert result["decision"] == decision
    assert result["thermal"]["status"] == "unavailable"
    assert result["state"] == "pending"


@pytest.mark.parametrize("group", ["runout", "stumping", "front-foot", "catch"])
def test_annotated_events(group):
    capture, _ = delivery(group, 3021)
    result = review(capture)
    assert result["positions"] and result["decision"] != "review"
    capture.case["observations"][0]["marks"][1][0] = 19
    with pytest.raises(LabError, match="frame|synchronous"):
        review(capture)


def test_bad_contact_order_and_thermal_origin():
    capture, _ = delivery(*DEMOS["nick"], demo=True)
    observations = []
    for name, frame in [("pad", 27), ("bat", 28)]:
        marks = []
        for camera in capture.cameras:
            marks.append([frame, *camera["calibration"]["pixels"][0]])
        observations.append(dict(name=name, marks=marks))
    capture.case["observations"] = observations
    with pytest.raises(LabError, match="sequence"):
        review(capture)
    capture.case["observations"] = []
    capture.thermal = {"sensor": "radiometric"}
    with pytest.raises(LabError, match="practice"):
        review(capture)


def test_contact_order_at_interception():
    capture, _ = delivery(*DEMOS["nick"], demo=True)
    marks = []
    for name, frame in [("bat", 27), ("pad", 28)]:
        pixels = [[frame, *stream["calibration"]["pixels"][0]] for stream in capture.cameras]
        marks.append(dict(name=name, marks=pixels))
    capture.case["observations"] = marks
    assert review(capture)["decision"] == "edge"
    capture.case["observations"] = [dict(name="pad", marks=marks[0]["marks"])]
    with pytest.raises(LabError, match="Pad-first"):
        review(capture)


def test_no_ball():
    capture, _ = delivery("lbw", 111)
    capture.case["no_ball"] = True
    assert review(capture)["decision"] == "not out"
    capture.case["no_ball"] = "yes"
    with pytest.raises(LabError, match="rule state"):
        review(capture)


def test_thermal_rejects_rgb():
    with pytest.raises(LabError, match="calibrated"):
        inspect({"sensor": "rgb"}, 0)
