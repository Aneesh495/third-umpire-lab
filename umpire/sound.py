"""Estimate arrival times and acoustic features from the original PCM samples."""

import json
from pathlib import Path

import numpy as np

from . import require
from .clock import align

FEATURES = ("peak", "high_fraction", "mid_fraction", "decay", "delay_error_ms", "lag_ms")


def transient(stream, samples, at):
    clock = align(stream["hz"], stream["pulses"])
    require(samples.dtype == np.int16 and samples.ndim == 1 and
            len(samples) == stream["count"] and 256 <= len(samples) <= 96000,
            "AUDIO", "Invalid PCM sample count")
    require(0 <= stream["distance"] <= 20, "AUDIO", "Invalid microphone distance")
    wave = samples.astype(float) / 32768
    time = clock.time(stream["start"] + np.arange(len(wave))) - stream["distance"] / 343
    require(time[0] < at - .02 and time[-1] > at + .025, "AUDIO", "Contact window truncated")
    energy = np.sqrt(np.convolve(wave**2, np.ones(24) / 24, "same"))
    noise = np.median(energy[time < at - .02])
    threshold = max(.04, 6 * noise)
    candidates = np.flatnonzero((abs(time - at) <= .018) & (energy > threshold))
    peak = float(np.max(energy[abs(time - at) <= .018]))
    event = dict(id=stream["id"], time=None, peak=peak, threshold=float(threshold), uncertainty=clock.bound)
    if not len(candidates):
        return event, None
    index = int(candidates[0])
    window = wave[index:index+512]
    require(len(window) == 512, "AUDIO", "Insufficient spectrum window")
    freq = np.fft.rfftfreq(len(window), clock.rate)
    spectrum = abs(np.fft.rfft(window * np.hanning(len(window))))**2
    total = np.sum(spectrum)
    high = np.sum(spectrum[freq >= 3000]) / total
    mid = np.sum(spectrum[(freq >= 1300) & (freq < 3000)]) / total
    decay = np.mean(window[300:]**2) / np.mean(window[:200]**2)
    event.update(time=float(time[index]), index=index, high=float(high), mid=float(mid), decay=float(decay))
    return event, window


def features(streams, samples, at):
    require(len(streams) == len(samples) <= 2, "AUDIO", "Unexpected microphone count")
    events, windows = [], []
    for stream, trace in zip(streams, samples):
        event, window = transient(stream, trace, at)
        events.append(event)
        windows.append(window)
    if len(events) != 2 or any(w is None for w in windows):
        return events, None
    first, second = events
    lag = np.argmax(np.correlate(windows[1], windows[0], "full")) - 511
    arrival = (second["time"] - first["time"]) * 1000
    correlation_delay = lag * 1000 / streams[0]["hz"]
    values = [np.mean([e[k] for e in events]) for k in ("peak", "high", "mid", "decay")]
    values.extend([abs(arrival + correlation_delay), abs(np.mean([first["time"], second["time"]]) - at) * 1000])
    return events, [float(x) for x in values]


def predict(model, vector):
    values = (np.asarray(vector) - model["mean"]) / model["scale"]
    logit = np.dot(values, model["weights"]) + model["bias"]
    return float(1 / (1 + np.exp(-np.clip(logit, -40, 40))))


def analyze(streams, samples, at, model=None):
    events, vector = features(streams, samples, at)
    result = dict(events=events, features=vector, score=None, baseline=None, label="uncertain")
    if len(events) != 2:
        return result
    if vector is None:
        if all(e["time"] is None for e in events):
            result.update(label="no edge", baseline=False)
        return result
    if model is None:
        model = json.loads(Path(__file__).with_name("model.json").read_text())
    score = predict(model, vector)
    lag = vector[-1]
    result.update(score=score, baseline=lag <= 6.)
    if vector[-2] > 1.5 or abs(events[0]["time"] - events[1]["time"]) > .001:
        return result
    if lag > 7:
        result["label"] = "no edge"
    elif lag <= 3 and score >= .8:
        result["label"] = "edge"
    elif lag <= 3 and score <= .2:
        result["label"] = "no edge"
    return result
