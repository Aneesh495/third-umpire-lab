# Physical calibration checks

The calibration study uses photographed checkerboards and measured room impulse
responses. The camera and audio sources are independent. They establish neither
a synchronized cricket rig nor the accuracy of a bat-edge decision.

## Camera geometry

The [OpenCV sample list](https://github.com/opencv/opencv/blob/49486f61fb25722cbcf586b7f4320921d46fb38e/samples/data/stereo_calib.xml)
contains thirteen stereo pairs. The [input hashes](../research/grid-inputs.json)
pin each JPEG from OpenCV 4.12.0. Use the [upstream license](https://github.com/opencv/opencv/blob/49486f61fb25722cbcf586b7f4320921d46fb38e/LICENSE).
The study keeps coordinates and residuals, with no copies of the original photographs.

The detector could not locate the full 9 by 6 grid in right02 and left05.
Fit intrinsics and the relative pose on pairs 01, 04, 07, 08, 11, 12 and 14.
Withhold 03, 06, 09 and 13. For each test pair, estimate the pose using only
its left image, then predict the right pixels. Also triangulate both views
with the workstation's ray intersection and compare adjacent distances to
the nominal one-square spacing. The sample lacks a verified physical square
size. A square is the unit of distance.

On macOS the 216 held-out right-image errors had a median of 0.269 px,
95th percentile of 0.755 px and maximum of 1.459 px. The 372 adjacent
distances had absolute errors of 0.0032, 0.0269 and 0.1181 squares at the
same percentiles. This is a static camera check. The generated trajectory
and timing distributions remain separate.

## Microphone timing

The [HOMULA-RIR dataset](https://doi.org/10.5281/zenodo.15053008) by Federico
Miotello, Paolo Ostan, Mirco Pezzoli, Luca Comanducci, Alberto Bernardini,
Fabio Antonacci and Augusto Sarti is licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The [study](https://arxiv.org/abs/2402.13896) describes the 64-channel
array. The archive contains two 48 kHz room responses and the published
coordinates. The report contains derived measurements only.

The production transient detector receives the first 100 ms of each
deconvolved response as PCM16. A common 50 ms quiet prefix supplies its
pre-event window. Sample indices use a common nominal clock. Subtract
distance divided by 343 m/s and compare corrected onsets between every
detected pair. This cancels the common emission offset. The study preserves
both unscaled and fourfold gain conditions. No channel was clipped.

| Source | Gain | Detected | Pairs | Median absolute delay error | P95 | Maximum |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | 1 | 11 / 64 | 55 | 0.332 ms | 0.771 ms | 0.906 ms |
| S2 | 1 | 20 / 64 | 190 | 0.397 ms | 1.073 ms | 1.275 ms |
| S1 | 4 | 64 / 64 | 2016 | 1.239 ms | 3.170 ms | 3.733 ms |
| S2 | 4 | 64 / 64 | 2016 | 1.595 ms | 4.107 ms | 4.814 ms |

The higher gain recovers weak signals and exposes large mismatches. The
reported coordinate order and the measured onset gradient disagree. The
study retains the published order. Channel assignment, room acoustics,
the propagation model and onset bias are potential contributors. The pair
counts share channels and are not independent observations. The nominal
sample clock cannot test cross-device drift. Use the synchronized practice
procedure to measure that.

## Replay

Run from the tagged checkout with the development environment installed.
Choose a fresh destination. The inputs total approximately 96 MB.

```sh
.venv/bin/python -m research.fetch_physical .local/physical-inputs
.venv/bin/python -m research.physical .local/physical-inputs .local/physical.json
.venv/bin/python -m research.physical .local/physical-inputs .local/physical.json --verify
```

The release includes physical.json in the study directory. Reproduce it with
the recorded platform and library versions. A different decoder can change
corner coordinates. Compare the distributions across platforms after replaying
each run on its original platform.
