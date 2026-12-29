"""Bind the reviewer action to one exact analysis, capture and set of citations."""

from . import require
from .storage import digest, encode


def seal(record, choice, reviewer, reason, citations):
    require(choice in record["choices"], "VERDICT", "Choice is outside the permitted review states")
    require(0 < len(reviewer.strip()) <= 64 and 0 < len(reason.strip()) <= 500,
            "REVIEWER", "Reviewer and reason are required")
    require(len(citations) == 2, "CITATION", "Cite both cameras")
    times = []
    for citation, view in zip(citations, record["tracking"]["views"]):
        require(citation["id"] == view["id"] and citation["frame"] in view["frames"],
                "CITATION", "Unknown frame")
        times.append(view["times"][view["frames"].index(citation["frame"])])
    require(abs(times[0]-times[1]) <= .004, "CITATION", "Frames are outside the pairing tolerance")
    selected = [v["frames"].index(c["frame"]) for v,c in zip(record["tracking"]["views"],citations)]
    require(any(r["indices"] == selected for r in record["tracking"]["rows"]), "CITATION", "No stereo pair")
    forecast = record["forecast"]
    findings = dict(profile=record["case"]["profile"], original=record["case"]["original"],
                    recommendation=record["decision"], reason=record["reason"], boundaries=record["rules"],
                    acoustic=record["sound"]["label"], thermal=record["thermal"]["status"],
                    hit_probability=forecast["hit_probability"] if forecast else None,
                    capture_sha256=record["capture_sha256"])
    return dict(version=2, findings=findings, case=record["case"]["id"], evidence_sha256=digest(encode(record)),
                reviewer=reviewer.strip(), choice=choice, reason=reason.strip(), citations=citations,
                state="deferred" if choice == "defer" else "decided")


def verify_action(record, action):
    calculated = seal(record, action["choice"], action["reviewer"], action["reason"], action["citations"])
    if action["version"] == 1:
        calculated["version"] = 1
        del calculated["findings"]
    require(encode(calculated) == encode(action), "VERDICT", "Receipt disagrees with the evidence")
