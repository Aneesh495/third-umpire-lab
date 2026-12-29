# Flight fitting

A single polynomial across a bounce can assign a false height at the wickets.

## Decision

Fit two vertical velocities joined at ground level with a shared horizontal velocity. Use only measurements through interception.

## Consequences

The model omits spin and aerodynamic curvature. A poor residual or missing impact pair blocks projection.

[Implementation](../../umpire/track.py) · [Diagram source](../diagrams/05-flight-fitting.dot)

![Flight fitting](../diagrams/05-flight-fitting.svg)
