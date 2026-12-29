# Independent replay

Checking only file hashes would accept rehashed changes to the outcome. The product solver could reproduce its own bug.

## Decision

Regenerate all held-out measurements. Use independent pose recovery, a separate bounce fit and native and browser rule calculations.

## Consequences

The replay needs matching toolchains and source. The native comparison covers the supported LBW subset.

[Implementation](../../umpire/../research/audit.py) · [Diagram source](../diagrams/12-independent-replay.dot)

![Independent replay](../diagrams/12-independent-replay.svg)
