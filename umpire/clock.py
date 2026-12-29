"""Device ticks map to the master clock through independently timed pulses."""

from dataclasses import dataclass

import numpy as np

from . import require


@dataclass(frozen=True)
class Clock:
    rate: float
    offset: float
    bound: float

    def time(self, tick):
        return self.offset + self.rate * tick

    def tick(self, seconds):
        return round((seconds - self.offset) / self.rate)


def align(hz, pulses):
    require(1000 <= hz <= 1e9 and 3 <= len(pulses) <= 64, "CLOCK", "Invalid timebase or pulse count")
    ticks, times = np.asarray(pulses, dtype=float).T
    require(np.isfinite(ticks).all() and np.isfinite(times).all() and
            np.all(np.diff(ticks) > 0) and np.all(np.diff(times) > 0),
            "CLOCK", "Pulses must be finite and strictly ordered")
    rate, local = np.polyfit(ticks - ticks[0], times, 1)
    require(abs(rate * hz - 1) <= 0.002, "CLOCK", "Clock drift exceeds 2000 ppm")
    error = np.max(np.abs(times - (local + rate * (ticks - ticks[0]))))
    bound = float(error + rate / 2)
    require(bound <= .001, "CLOCK", "Pulse residual exceeds 1 ms")
    return Clock(float(rate), float(local - rate * ticks[0]), bound)


def check_mark(clock, pulses, mark):
    tick, seconds = mark
    require(type(tick) is int and np.isfinite(seconds) and all(tick != p[0] for p in pulses),
            "CLOCK", "Expected a separate clock check tick")
    return abs(clock.time(tick)-seconds)


def pair(left, right, tolerance=.004):
    """Monotone nearest-neighbour matching. Never recycle a dropped view."""
    cursor = 0
    for index, time in enumerate(left):
        while cursor + 1 < len(right) and abs(right[cursor + 1] - time) < abs(right[cursor] - time):
            cursor += 1
        if cursor < len(right) and abs(right[cursor] - time) <= tolerance:
            yield index, cursor
            cursor += 1
