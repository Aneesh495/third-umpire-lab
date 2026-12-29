# Third Umpire Lab

Review a cricket delivery frame by frame. Move between two cameras, listen to
the corrected microphone traces, inspect the projected wicket crossing and
record the decision with its frame citations.

![Reviewing a marginal LBW](docs/workstation.png)

The project is an independent research tool. It has no ICC approval.
The six simulated deliveries use a marked ball and bat. The two real excerpts
have a single camera and support 2D inspection only.

## Open the workstation

1. Download **workstation.zip** from the [latest preview](https://github.com/Aneesh495/third-umpire-lab/releases).
2. Extract it and open `desk/review.html` in Chrome or Chromium. It runs offline.
3. Select **Borderline LBW**, **Bat edge** or **Doubtful transient**. Click an
   onset to jump to the nearest frame. Click an image to magnify it.
4. Choose a paired frame. Enter your name, choose a decision and explain it.
   Freeze the evidence, then export JSON. Keep the receipt with the whole desk.

The projected hit chance models the spread of the estimated crossing. The
wicket category uses the ball centre and overlap under the selected edition.
A high hit chance can coexist with umpire's call.

## Run from source

Use Python 3.13, a C++17 compiler for the independent check and Chromium.
The release workflow uses CPython 3.13.11 and Ubuntu 24.04.

```sh
make bootstrap test demo
.venv/bin/python -m playwright install chromium
make acceptance verify
```

A new run uses a fresh output directory. Set `OUT=.local/run2` on every target
for a second run. On macOS you can set `CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`
for the two browser checks.

```sh
.venv/bin/umpire verify .local/desk
.venv/bin/umpire ingest .local/one .local/desk/nick.tul
.venv/bin/umpire decide .local/one import edge --reviewer "A. Patel" --reason "Both onsets align with the bat" > .local/edge.json
.venv/bin/umpire verify .local/one --receipt .local/edge.json
```

For a wheel install, use `python3.13 -m pip install third_umpire_lab-0.1.0rc4-py3-none-any.whl`.
The entry point is `umpire`. The embedded workstation is generated locally by
`umpire demo desk`. The [recording guide](docs/operator.md) covers direct
video and WAV import with the optional video dependency.

## Evidence

The fixed generated campaign uses 360 cases in 12 groups. All 30 hidden-contact
and 30 missing-microphone cases deferred. The acoustic comparison reports
coverage alongside sensitivity and specificity. The real video experiment trains
on the leave and evaluates 15 marked points in the pull shot. It has no
synchronized stereo or physical edge reference.

- [Study design and limits](docs/study.md)
- [Physical calibration results](docs/physical.md)
- [Practice photographs and setup guide](docs/practice/README.md)
- [Recording and recovery guide](docs/operator.md)
- [Capture and receipt contract](docs/contract.md)
- [Pinned playing conditions](docs/policy.md)
- [Four walkthroughs](docs/walkthroughs.md)
- [Architecture, decisions and diagrams](docs/architecture.md)
- [Footage license and attribution](umpire/media/NOTICE.txt)

The separate physical checks use stereo checkerboards, microphone impulse
responses and a thermal reference plate. Run `make physical` after the study
to download and replay those inputs. The project still needs synchronized
practice footage, measured cross-device drift and radiometric bat-contact
localization. Thermal is unavailable in the demo.
