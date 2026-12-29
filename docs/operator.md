# Practice capture and recovery

## Set up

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
