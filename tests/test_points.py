from umpire.points import MEDIA, assess, train
from umpire.storage import read_json


def test_holdout_clip():
    model = read_json((MEDIA.parent/"point-model.json").read_bytes())
    fitted = train()
    assert fitted["positives"] >= 10
    report = assess(model)
    assert len(report["rows"]) == 15
    assert report["correct"] >= 12
