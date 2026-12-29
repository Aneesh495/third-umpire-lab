# Radiometric boundary

Visible camera color provides no temperature measurement. Contact must be compared against a local pre-hit baseline.

## Decision

Require a declared radiometric stream, sensor identification, kelvin values and moving bat coordinates. Keep the residual separate from the verdict.

## Consequences

Hardware validation remains open. Missing thermal input has its own status.

[Implementation](../../umpire/thermal.py) · [Diagram source](../diagrams/08-radiometric-boundary.dot)

![Radiometric boundary](../diagrams/08-radiometric-boundary.svg)
