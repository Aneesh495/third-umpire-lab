"""Train on generated PCM only. Freeze seed ranges before generating examples."""

import json
from pathlib import Path

import numpy as np

from .fixtures import audio
from .sound import FEATURES, features, predict

SPLITS = {"fit": [1000, 1240], "check": [2000, 2060], "pilot": [3000, 3360], "held_out": [4000, 4360],
          "demos": [9101, 9107]}


def examples(split):
    for seed in range(*SPLITS[split]):
        rng = np.random.default_rng(seed)
        kind = ("bat", "pad", "foot", "bat", "echo")[seed % 5]
        at = .012 if kind == "foot" else .004 if kind == "echo" else rng.uniform(-.002, .002)
        streams, samples, _ = audio(rng, kind, at)
        _, vector = features(streams, samples, 0)
        yield vector, int(kind == "bat")


def train():
    x, y = map(np.asarray, zip(*examples("fit")))
    mean, scale = x.mean(axis=0), x.std(axis=0)
    x = (x - mean) / scale
    rng = np.random.default_rng(77)
    weights = rng.normal(0, .1, x.shape[1])
    bias = 0.
    steps = 800
    for _ in range(steps):
        prediction = 1 / (1 + np.exp(-(x @ weights + bias)))
        residual = prediction - y
        weights -= .12 * (x.T @ residual / len(y) + .005 * weights)
        bias -= .12 * residual.mean()
    model = dict(features=FEATURES, splits=SPLITS, seed=77, steps=steps,
                 mean=mean.tolist(), scale=scale.tolist(), weights=weights.tolist(), bias=float(bias))
    check = list(examples("check"))
    model["check_correct"] = sum(bool(predict(model, v) >= .5) == bool(y) for v, y in check)
    return model


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
