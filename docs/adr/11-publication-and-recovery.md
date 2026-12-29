# Publication and recovery

A failed write can leave the analyst with a partial desk. Duplicate requests can conflict.

## Decision

Use a per-destination directory reservation, stage on the same volume and rename the completed directory.

## Consequences

A hard interruption can leave an abandoned reservation. The operator guide describes recovery.

[Implementation](../../umpire/workstation.py) · [Diagram source](../diagrams/11-publication-and-recovery.dot)

![Publication and recovery](../diagrams/11-publication-and-recovery.svg)
