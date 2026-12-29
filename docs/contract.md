# Capture v1

A .tul is a ZIP with capture.json at its root. Generate a concrete example
with `umpire demo desk` and read it using `unzip -p desk/nick.tul capture.json`.
No extraction is needed for intake. Use UTF-8, finite numbers and unique keys.

- **case** has version 1, a lowercase ID, origin generated or practice, kind,
  profile, original, boolean attempt, keeper, attempt_run and no_ball, wicket
  dimensions and observations. Practice requires capture_date and permission.
  The profile and kind keys are enumerated in [rules.py](../umpire/rules.py).
  Wicket dimensions are half-width, stump height, bail extension and ball radius
  in metres. The positive x axis points off side, y points from the striker
  toward the bowler and z points up. Orient the survey to the striker.
- **cameras** contains two streams. Each has an ID, nominal ticks per second
  (hz), ordered [device tick, master second] pulses, [width, height] size,
  [frame number, tick] stamps and the frame ID for first interception. PNGs
  occupy view0/0.png, view0/1.png and so on by ordinal. A gap in a frame ID
  indicates a drop. Clock times are relative to the impact window.
- **calibration** contains matching world and pixels arrays, a 3 by 3 intrinsic
  matrix and distortion [k1, k2, p1, p2, k3]. Use at least eight noncoplanar
  surveyed points. Pixels use top-left origin. Check withheld points separately.
  Optional check_grid has independent world and pixels arrays. Optional
  check_mark is a [tick, master second] pair outside the fitted pulses.
  The importer rejects a grid point with over two pixels of residual or
  a check mark with over one millisecond of error. Missing checks appear
  as null in the case JSON.
- **microphones** contains zero to two streams. Each has ID, hz, pulses, start
  tick, count and distance to the contact in metres. The mic0.pcm and mic1.pcm
  payloads are signed little-endian 16-bit mono. The arrival correction assumes
  343 m/s. Keep at least 20 ms before and 25 ms after interception.
- **observations** are named pairs of [frame ID, u, v] marks. A break and the
  furthest grounded point at the same instant support crease review. Front-foot
  marks represent the rearmost relevant part at landing. Use a separate rig
  oriented to the bowler's end. Control and ground-touch are human annotations,
  with the chronology checked by the engine. They presuppose a verified catch
  sequence and a valid wicket break. The data cannot prove possession alone.
- **thermal** is null by default. Documented practice captures can supply
  radiometric frames in kelvin, serial, calibration_id, ticks, hz, pulses
  and a registered bat centre per frame. The adapter compares an aligned
  post-contact patch against a median pre-contact patch. Sensor identity and
  permissions are operator declarations. The lab cannot authenticate hardware.

Each case JSON has the input SHA-256 and a digest of the installed package
source, assets and profiles. The desk manifest covers the page and inputs.
The v2 receipt carries a hash of canonical case JSON, the paired frame IDs,
a reviewer decision and the findings behind it. The verifier checks the original
call, profile, boundaries, sensor status and recommendation as well as the
reviewer selection. The v1 format remains readable with its original desk. A hash detects changes. It does not authenticate a signer.
Use the original desk with the receipt. A full replay recomputes the decision
from the source frames and samples. Cross-platform replay allows absolute
roundoff of 1e-10 for floating measurements. The digest, types, frame IDs,
counts, policy categories and reviewer decisions must match exactly.
