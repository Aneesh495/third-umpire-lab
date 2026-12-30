"""Split the existing self-contained synthetic review for public Pages.

The local offline review is not modified. The public variant keeps every
original case and silent clip unchanged, but only fetches a selected payload.
"""
import argparse
import base64
import json
from pathlib import Path


OPEN = '<script id="data" type="application/json">'
CLOSE = "</script>"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def split(directory):
    html = directory / "review.html"
    original = html.read_text()
    before, sep, tail = original.partition(OPEN)
    assert sep and tail.count(CLOSE) >= 1
    raw, sep2, after = tail.partition(CLOSE)
    assert sep2
    data = json.loads(raw)
    assert data["cases"] and all(c["result"]["case"]["origin"] == "generated" for c in data["cases"])
    out = directory / "payloads"
    out.mkdir(exist_ok=False)
    cases = []
    for i, case in enumerate(data["cases"]):
        name = f"case-{i}.json"
        body = compact(case)
        (out / name).write_text(body, encoding="utf-8")
        assert json.loads(body) == case
        cases.append({"name": case["name"], "hash": case["hash"], "href": "payloads/" + name})
    credits = data["credits"]
    for i, clip in enumerate(credits["clips"]):
        name = f"clip-{i}.webm"
        media = base64.b64decode(clip.pop("video"), validate=True)
        (out / name).write_bytes(media)
        clip["media_url"] = "payloads/" + name
    manifest = dict(cases=cases, credits=credits, profiles=data["profiles"])
    hosted = before + OPEN + compact(manifest) + CLOSE + after
    assert len(hosted.encode("utf-8")) < len(original.encode("utf-8")) // 4, "Manifest did not reduce initial bytes"
    html.write_text(hosted, encoding="utf-8")
    print(json.dumps({"before_html_bytes": len(original.encode("utf-8")),
                      "after_html_bytes": len(hosted.encode("utf-8")), "cases": len(cases)}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    split(p.parse_args().directory)
