# Clock calibration

A frame rate alone cannot recover drift or gaps. Independent device clocks must refer to the same event.

## Decision

Fit an affine tick map from at least three pulses. Match each view once within four milliseconds.

## Consequences

The model rejects excessive drift and residuals. A nonlinear clock requires a new calibration interval.

[Implementation](../../umpire/clock.py) · [Diagram source](../diagrams/02-clock-calibration.dot)

![Clock calibration](../diagrams/02-clock-calibration.svg)
