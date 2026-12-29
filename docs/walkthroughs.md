# Walkthroughs

## 1. A marginal LBW

Select Borderline LBW and click Bounce, then Impact. The red centre and
blue bat mark are detected in [scene.py](../umpire/scene.py). The two camera
rays intersect in [geometry.py](../umpire/geometry.py). The estimator in
[track.py](../umpire/track.py) finds a joined bounce and predicts the height
at y = 0. The centre crosses just outside the off stump. The radius still
overlaps the wicket. The 2024 profile keeps the not-out call.
Open the calibration panel for residuals and the other edition's boundaries.

## 2. A bat edge and a delayed transient

Select Bat edge. Listen to the two channels and inspect both onset citations.
[clock.py](../umpire/clock.py) fits a tick-to-time transform.
[sound.py](../umpire/sound.py) corrects the microphone distances, extracts
spectral fractions and checks waveform delay. The short bat separation agrees.
Doubtful transient has a late sound and an ambiguous separation. Only defer
is available. The acoustic signal alone cannot assign a contact surface.

## 3. A broken wicket

Select Run out. Use the break and ground buttons to inspect the yellow
operator marks. [observations.py](../umpire/observations.py) reconstructs
those points in the two calibrated views. Their common time matters.
The crease threshold is 1.2192 m. A point within 15 mm of the threshold
leaves the review open. This fixture assumes a valid break and the marked
point is the furthest grounded part.

## 4. Preserve and challenge a decision

Select Bail height. The Test edition projects a hit above the stump tops
but inside the bail extension. Open Calibration to compare the 2024 edition.
The reviewer may retain the original not-out decision if the evidence is
insufficient. Explain that choice in the reason field.

Select a paired frame, enter a reviewer and reason, then freeze and export.
[receipt.py](../umpire/receipt.py) checks the frame IDs, time tolerance,
allowed decisions and evidence digest. [workstation.py](../umpire/workstation.py)
reopens the underlying capture and recomputes the case. To see why a new
file hash is insufficient, run `.venv/bin/python -m research.controls .local/desk`.
The controls modify copies of the evidence and recompute the ordinary hashes.
Six must fail on replay. A seventh alters the embedded browser decision and must fail the player check.
