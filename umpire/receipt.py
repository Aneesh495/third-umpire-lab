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
    return dict(version=1, case=record["case"]["id"], evidence_sha256=digest(encode(record)),
                reviewer=reviewer.strip(), choice=choice, reason=reason.strip(), citations=citations,
                state="deferred" if choice == "defer" else "decided")


def verify_action(record, action):
    calculated = seal(record, action["choice"], action["reviewer"], action["reason"], action["citations"])
    require(calculated == action, "VERDICT", "Receipt disagrees with the evidence")
