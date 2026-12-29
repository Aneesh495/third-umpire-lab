# Practice capture and recovery

## Set up

Use the [photographic guide](practice/README.md) to inspect sight lines,
equipment, and contact visibility before placing the rig.

Get permission to capture and redistribute the training session. Log its
date and scope. Keep identities and unpublished material out of the release.

Set a square camera facing the crease and a second looking down the pitch
from behind the bowler. Keep the ball visible in both views from before the
bounce through interception. Lock focus, resolution and zoom. Use a fixed
rig and short exposures. The current stereo path needs a red ball and a blue
bat marker 140 mm above the point to be measured.

Survey stump ends and the popping crease. Add elevated targets across the
volume. Measure intrinsics and lens coefficients at the capture focal length.
Fit a pose using the survey. Reserve a separate ruler grid at different
depths, and log its reprojection errors. A poor fit can be caused by changed
zoom, incorrect coordinates or a nearly flat survey.

Run a flash and wired audio pulse from the same time reference before,
during and after capture. Record the actual tick and master time in each
stream. Check a withheld pulse for drift. Keep both microphone paths,
distance to contact and actual PCM rate. A clap heard at different microphones
requires a propagation correction. Preserve missing frame IDs and variable
timing. Do not infer timing from nominal frame rate alone.

## Import recordings

Install the video extra with `python3.13 -m pip install '.[video]'`
from the source directory. A local wheel can be installed by adding `[video]`
to the wheel filename in the same command.

Use a single-video-track file per view and a mono 16-bit PCM WAV per microphone.
Keep the device frame log. Start with the capture.json read from a demo .tul
for the schema. Replace the example site, geometry, clocks and annotations with
the actual survey. Set the outer version to 1. Use practice provenance with
a date and permissions reference. Place the files alongside recording.json.

For each camera remove stamps and supply these fields.

- file is the recording's filename, for example square.mkv.
- first_tick is the device tick for the first presented frame.
- frame_ids is the ordered list of device frame numbers for the decoded
  frames. Keep gaps. Do not renumber after a drop.
- impact is the device frame number at first interception.

For each microphone replace count with file, for example mic-1.wav. Use the
sample index of the first recording sample for start and the actual sample
rate for hz. The importer takes audio from the WAV files only.

Run `umpire ingest review recording.json`. The importer reads presentation
timestamps, converts their difference from the first frame to device ticks
and adds first_tick. It rejects missing timestamps, duplicate ticks, changes
of resolution and mismatched counts. The new desk includes import.tul with
lossless decoded frames, PCM and the hashes of the recording files. Verify
against that normalized archive. Keep the originals for a separate source
comparison. The decoder path was tested with generated variable-rate FFV1
and mono WAV. Physical video and field microphones require separate validation.

## Inspect and export

Use the example capture in the contract to prepare a new ZIP. Run
`umpire ingest review capture.tul`. Look at the calibration panel and
individual frame citations first. Check the sound peak against contact.
The reviewer should defer on a missing view, a conflicting transient or a
poor fit. Click the frame number to return to that timestamp. The preview
is JPEG. The signed-off source is the corresponding lossless capture.

The export records a decision locally. Reloading the page resets the form.
Keep the JSON and the complete desk. Verify both before sharing. If the
source revision has changed, replay with the original wheel.

## Failure recovery

A new desk is staged next to its destination. Invalid input, cancellation
or a failed write removes staging on normal exception handling. Duplicate
destinations return EXISTS. BUSY indicates a reservation. After an abrupt
process exit, check for an active writer before removing its abandoned
empty lock directory. Preserve any partial files until the source capture
is available. Retry with a fresh destination.

Check error codes in stderr. CLOCK means the timebase or marker fit failed.
CALIBRATION identifies geometry or lens problems. REPLAY means the stored
result does not match the recomputed evidence. The workflow never repairs
a disputed receipt in place.

The intake ceiling is 100 MB compressed and expanded, 120 million decoded
pixels, 240 frames per view, four seconds of video, two microphones with
96,000 samples each and four million thermal pixels. Use trusted captures.
For larger sessions, split into individual deliveries. Keep local project
usage under 5 GB and total Mac usage under 400 GB including the environment.
