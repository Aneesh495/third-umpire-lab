from umpire.points import MEDIA, assess, train, track
from umpire.storage import read_json


def test_holdout_clip():
    model = read_json((MEDIA.parent/"point-model.json").read_bytes())
    fitted = train()
    assert fitted["positives"] >= 10
    report = assess(model)
    assert len(report["rows"]) == 15
    assert report["correct"] >= 12
    stored = read_json((MEDIA.parent/"clip-tracks.json").read_bytes())["tracks"]["pull"]
    decoded = track("pull", model)
    for row in report["rows"]:
        key = str(row["frame"])
        assert key in stored and key in decoded
        assert all(abs(a-b) < 2 for a,b in zip(stored[key]["center"],decoded[key]["center"]))
