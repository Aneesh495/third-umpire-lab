import zipfile

import pytest

from umpire import LabError
from umpire.fixtures import DEMOS, delivery
from umpire.receipt import seal, verify_action
from umpire.storage import digest, encode, pack, read_json, stage, unpack
from umpire.workstation import build, same_measurement, verify


def test_cross_platform_roundoff():
    original = {"point": [1., 2., 3.], "frame": 27, "decision": "out"}
    assert same_measurement(original, dict(original, point=[1., 2., 3. + 5e-13]))
    assert not same_measurement(original, dict(original, point=[1., 2., 3. + 1e-7]))
    assert not same_measurement(original, dict(original, frame=27.0))
    assert not same_measurement(original, dict(original, decision="not out"))


def test_atomic_recovery(tmp_path):
    path = tmp_path/"demo"
    with pytest.raises(RuntimeError):
        with stage(path) as pending:
            (pending/"partial").write_text("interrupted")
            with pytest.raises(LabError, match="reserved"):
                with stage(path):
                    pass
            raise RuntimeError
    assert not list(tmp_path.iterdir())
    with stage(path) as pending:
        (pending/"complete").write_text("ok")
    with pytest.raises(LabError, match="new destination"):
        with stage(path):
            pass
    assert (path/"complete").read_text() == "ok"


def test_archive_validation(tmp_path):
    path = tmp_path/"capture.tul"
    capture, _ = delivery(*DEMOS["nick"], demo=True)
    pack(capture, path)
    loaded = unpack(path)
    assert loaded.case == capture.case
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("../outside", b"unexpected")
    with pytest.raises(LabError, match="stream"):
        unpack(path)
    assert not (tmp_path/"outside").exists()
    with pytest.raises(LabError, match="Duplicate"):
        read_json(b'{"version":1,"version":2}')


def test_replay_and_review(tmp_path):
    path = tmp_path/"review"
    source = tmp_path/"capture.tul"
    capture, _ = delivery(*DEMOS["borderline"], demo=True)
    pack(capture, source)
    build(path, source)
    record = read_json((path/"import.json").read_bytes())
    citations = [dict(id=v["id"], frame=27) for v in record["tracking"]["views"]]
    action = seal(record, "not out", "Reviewer", "Marginal", citations)
    assert verify(path, action)["actions"] == 1
    assert action["findings"]["boundaries"]["wicket"] == "umpire's call"
    with pytest.raises(LabError, match="disagrees"):
        verify_action(record, dict(action, findings=dict(action["findings"], thermal="measured")))
    with pytest.raises(LabError, match="permitted"):
        verify_action(record, dict(action, choice="out"))
    with pytest.raises(LabError, match="frame"):
        verify_action(record, dict(action, citations=[dict(id="square", frame=99), citations[1]]))
    with pytest.raises(LabError, match="pairing"):
        verify_action(record, dict(action, citations=[dict(id="square", frame=26), citations[1]]))
    with pytest.raises(LabError, match="disagrees"):
        verify_action(record, dict(action, evidence_sha256="0"*64))
    record["decision"] = "out"
    updated = encode(record)
    (path/"import.json").write_bytes(updated)
    manifest = read_json((path/"manifest.json").read_bytes())
    manifest["files"]["import.json"] = digest(updated)
    (path/"manifest.json").write_bytes(encode(manifest))
    with pytest.raises(LabError, match="changed"):
        verify(path)
