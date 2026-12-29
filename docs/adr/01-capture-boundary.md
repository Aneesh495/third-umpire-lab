# Capture boundary

A delivery can include unequal streams and missing frames. A single movie would hide original ticks and force resampling.

## Decision

Keep a ZIP of numbered lossless frames, PCM and versioned metadata. Validate the entire index before decoding.

## Consequences

The operator must prepare a capture. The intake can reject a missing or additional payload before it becomes review evidence.

[Implementation](../../umpire/storage.py) · [Diagram source](../diagrams/01-capture-boundary.dot)

![Capture boundary](../diagrams/01-capture-boundary.svg)
