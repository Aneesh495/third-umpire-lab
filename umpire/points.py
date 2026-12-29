"""Small supervised point detector for red cricket balls in the annotated clips."""

from pathlib import Path

import cv2
import numpy as np

from . import require
from .storage import digest, read_json

MEDIA = Path(__file__).parent / "media"


def images(name):
    credits = read_json((MEDIA/"credits.json").read_bytes())
    clip = next(item for item in credits["clips"] if item["name"] == name)
    path = MEDIA / (name + ".webm")
    require(digest(path.read_bytes()) == clip["sha256"], "MEDIA", "Unexpected clip")
    stream = cv2.VideoCapture(str(path))
    try:
        for i in range(100):
            ok, frame = stream.read()
            require(ok and frame.shape == (540, 960, 3), "MEDIA", "Unexpected decoded frame")
            yield i, frame
    finally:
        stream.release()


def candidates(image):
    """Find connected red patches, then let the learned classifier rank them."""
    blue, green, red = cv2.split(image.astype(np.int16))
    mask = (red > 100) & (red - green > 60) & (red - blue > 25)
    count, ids, stats, centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    rows = []
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if not 12 <= area <= 175 or max(w, h) > 22:
            continue
        patch = image[y:y+h, x:x+w][ids[y:y+h, x:x+w] == i].astype(float)
        b, g, r = patch.mean(axis=0)
        rows.append((centers[i], [r-g, r-b, b-g, area, area/(w*h), min(w,h)/max(w,h)]))
    return rows


def train():
    marks = read_json((MEDIA/"points.json").read_bytes())
    targets = {i: (x,y) for i,x,y in marks[marks["train"]]}
    features, labels = [], []
    for i, image in images(marks["train"]):
        if i not in targets:
            continue
        for center, vector in candidates(image):
            labels.append(float(np.linalg.norm(center-targets[i]) < marks["radius_px"]))
            features.append(vector)
    x, y = np.asarray(features), np.asarray(labels)
    mean, scale = x.mean(axis=0), x.std(axis=0)
    x = (x-mean)/scale
    weights = np.random.default_rng(102).normal(0, .01, x.shape[1])
    bias = 0.
    balance = np.where(y == 1, len(y)/y.sum(), len(y)/(len(y)-y.sum()))/2
    for _ in range(600):
        error = (1/(1+np.exp(-(x @ weights+bias))) - y)*balance
        weights -= .15*(x.T @ error/len(y) + .01*weights)
        bias -= .15*error.mean()
    return dict(seed=102, steps=600, pixels="BGR", mean=mean.tolist(), scale=scale.tolist(),
                bias=float(bias), weights=weights.tolist(), positives=int(y.sum()), samples=len(y))


def locate(image, model):
    scored = []
    for center, v in candidates(image):
        values = (np.asarray(v)-model["mean"])/model["scale"]
        score = float(1/(1+np.exp(-np.dot(values,model["weights"])-model["bias"])))
        scored.append((score, center.tolist()))
    scored.sort(reverse=True)
    if not scored or scored[0][0] < .8 or (len(scored)>1 and scored[0][0]-scored[1][0] < .08):
        return None
    return dict(center=scored[0][1], score=scored[0][0])


def track(name, model):
    """Require a short contiguous run of physically plausible image displacements."""
    points = {i: p for i, frame in images(name) if (p := locate(frame, model))}
    chains = []
    for index, value in points.items():
        if not chains:
            chains.append([index])
            continue
        last = chains[-1][-1]
        gap = index-last
        delta = np.linalg.norm(np.subtract(value["center"], points[last]["center"]))
        if gap <= 2 and delta <= 48*gap:
            chains[-1].append(index)
        else:
            chains.append([index])
    return {str(i): points[i] for chain in chains if len(chain) >= 3 for i in chain}


def assess(model):
    marks = read_json((MEDIA/"points.json").read_bytes())
    target = {i: [x,y] for i,x,y in marks[marks["test"]]}
    rows = []
    points = track(marks["test"], model)
    for index in target:
        point = points.get(str(index))
        error = float(np.linalg.norm(np.subtract(point["center"],target[index]))) if point else None
        rows.append(dict(frame=index, annotated=target[index], predicted=point, error_px=error))
    return dict(clip=marks["test"], rows=rows, predictions=len(points), correct=sum(r["error_px"] is not None and
                r["error_px"] < marks["radius_px"] for r in rows), missed=sum(r["predicted"] is None for r in rows))


if __name__ == "__main__":
    import json
    model = train()
    print(json.dumps(dict(model=model, evaluation=assess(model)), indent=2))
