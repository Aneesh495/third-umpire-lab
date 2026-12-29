from umpire.fixtures import DEMOS, delivery
from umpire.sound import analyze


def sample(name):
    c, truth = delivery(*DEMOS[name], demo=True)
    return analyze(c.microphones, c.samples, 0), truth


def test_impulse_alignment():
    result, truth = sample("nick")
    assert result["label"] == "edge"
    for pulse, expected in zip(result["events"], truth["arrivals"]):
        assert abs(pulse["time"] - expected) < .0004


def test_pad_versus_echo():
    pad, _ = sample("borderline")
    assert pad["baseline"] and pad["label"] == "no edge"
    echo, _ = sample("doubt")
    assert echo["label"] == "uncertain"


def test_mic_missing():
    capture, _ = delivery("missing-mic", 3231)
    result = analyze(capture.microphones, capture.samples, 0)
    assert result["label"] == "uncertain" and result["score"] is None
