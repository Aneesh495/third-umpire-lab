# Ball and bat markers

The miniature gives the operator known high-chroma reference points. A general-purpose video detector would need more training material.

## Decision

Find red and blue centroids and apply the measured vertical offset to the bat marker. Reject large or tiny regions.

## Consequences

The rig needs the specified marker colors. Occlusion and poor separation cause missing points.

[Implementation](../../umpire/scene.py) · [Diagram source](../diagrams/04-ball-and-bat-markers.dot)

![Ball and bat markers](../diagrams/04-ball-and-bat-markers.svg)
