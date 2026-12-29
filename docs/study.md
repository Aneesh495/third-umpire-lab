# Measurement protocol

Use the release's measurements.zip with the tagged source. The study contains
one JSON line per delivery with the measured errors, labels, camera reference
points, clock checks, decoded observations, outcomes and input digests.
The source and dependency revisions, peak RSS and wall time are in run.json.

## Geometry

Each independent grid contains 12 target points excluded from pose fitting.
A sixth timing mark is excluded from the affine clock fit. The frame error
compares recovered timestamps against generator time. The 3D error compares
paired ball centres with the mean position at the original exposure times.
The projected crossing and impact errors use only supported flights. The
independent solver uses inverse lens iteration, DLT, ray alignment and a
continuous bounce search. Compare the median, 95th percentile and maximum
for each quantity. These grids and clocks are simulated.

For the four annotated fixture groups, the independent evaluator also
reconstructs the marks, retimes them from the stream ticks and recomputes
an outcome. It checks the crease position at the break, the landing point
of the front foot and the ordering of control and ground contact. The
generated cases use a common crease, a known valid break and the simple
catch chronology described in the capture contract.

## Audio

The fixed split is in [train.py](../umpire/train.py). The acoustic learner
starts from random weights and takes 800 full-batch updates on 240 generated
traces. A separate 60-example check is recorded in model.json. A held-out
delivery combines two independently timed signals. The timing baseline
accepts any aligned transient within 6 ms. The matched comparison uses
exactly the rows classified by the learned model. Sensitivity and specificity
exclude abstentions. Inspect the abstention counts for both classes and the
per-sound breakdown before interpreting those rates.

The pilot missed several combinations. Its original results and the reason
for replacing the split are in [attempts](../research/attempts/README.md).
The corrected held-out range is 4000 through 4359. Each group contains 30
deliveries, with both rule editions. The dataset contains clean synthetic
tones, simple reflections, a restricted camera model and controlled marker
colors. A physical test may have much worse performance.

## Real clips

The rights-cleared leave and pull are silent excerpts from the same match.
A candidate detector uses connected red pixels, color differences, extent and
compactness. A logistic fit on the leave uses seed 102 and 600 steps. The pull
is evaluated on 15 manually marked visible frames within eight pixels.
The viewer uses a fixed set of point predictions generated on macOS and
bound to the trained model in clip-tracks.json. Decoding on Linux changes
some pixels. The release regenerates the evaluation and checks the annotated
centres against that fixed set. Unmarked frames have no verified negative label. This small experiment
cannot estimate false positives across whole matches or acoustic accuracy.

## Verification

Run `make verify` with the corresponding revision and OUT directory. The
verifier regenerates the raw arrays, checks the input fingerprints, compares
the independent outcomes and validates counters. Numeric comparisons allow
1e-7 absolute or relative error. A different codec or numeric library can
cause reproducibility failures. Keep the original evidence and record the
failure. Regenerate on the same platform as run.json for byte-identical
input hashes. The simulated renderer uses floating-point operations whose
last bits can vary by platform. Compare independent runs through the reported
metrics and decisions. No billable compute or remote training is required.
