# Uncertainty

The projected centre alone hides marginal cases. The fit and timebase contribute different errors.

## Decision

Combine the residual, reprojection term and timing displacement into a scale. Integrate a truncated Gaussian over the expanded wicket.

## Consequences

The result depends on stated assumptions. The scale requires physical calibration before it can be used as an empirical probability.

[Implementation](../../umpire/review.py) · [Diagram source](../diagrams/06-uncertainty.dot)

![Uncertainty](../diagrams/06-uncertainty.svg)
