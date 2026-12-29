# Calibrated pose

The pitch is almost planar. A flat homography cannot recover ball height reliably.

## Decision

Use surveyed points at multiple elevations, fixed intrinsics and radial plus tangential distortion. Check the resulting pose on a separate grid.

## Consequences

The operator needs a lens survey. An altered focal length invalidates the demonstration setup.

[Implementation](../../umpire/geometry.py) · [Diagram source](../diagrams/03-calibrated-pose.dot)

![Calibrated pose](../diagrams/03-calibrated-pose.svg)
