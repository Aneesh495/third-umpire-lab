# Acoustic contact

A pad strike can produce a transient near the bat. A single onset also cannot detect channel disagreement.

## Decision

Correct propagation, compare two windows and train on frequency, energy, decay and delay features. Retain a timing-only baseline.

## Consequences

The model can abstain. Generated audio does not cover changing microphones or real match noise.

[Implementation](../../umpire/sound.py) · [Diagram source](../diagrams/07-acoustic-contact.dot)

![Acoustic contact](../diagrams/07-acoustic-contact.svg)
