import pytest

from umpire.rules import lbw, zone

WICKET = [.1143, .7112, .012, .036]


def call(x=0, z=.4, impact=0, landing=0, original="not out", attempt=True, distance=1.5, length=3):
    flight = dict(pitch=[landing, distance + length, .036], impact=[impact, distance, .4], target=[x, 0, z])
    return lbw("cup-2024", WICKET, flight, original, attempt)


def test_different_editions():
    flight = dict(pitch=[0, 4, .036], impact=[0, 1, .4], target=[0, 0, .718])
    assert lbw("cup-2024", WICKET, flight, "not out", True)[0] == "not out"
    assert lbw("test-2026", WICKET, flight, "not out", True)[0] == "out"


@pytest.mark.parametrize("original", ["out", "not out"])
def test_marginal(original):
    assert call(x=.13, original=original)[:2] == (original, "umpire's call")
    assert call(impact=-.13, original=original)[0] == original
    assert call(landing=-.12, original=original)[0] == "not out"
    assert call(impact=.17, attempt=False, original=original)[0] == "out"
    assert call(impact=-.17, attempt=False, original=original)[0] == "not out"


def test_interception_limits():
    assert call(distance=3)[0] == "not out"
    assert call(distance=2.51, length=.39)[0] == "not out"
    assert call(distance=2.5, length=.2)[0] == "out"
    assert call(distance=2.6, length=.41)[0] == "out"
    assert call(distance=3, original="out")[0] == "out"


def test_corner():
    assert zone(.14, .74, .1143, .7112, .036) == "missing"
    assert zone(.1143, .7112, .1143, .7112, .036) == "hitting"
