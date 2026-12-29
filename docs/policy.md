# Supported review rules

The profiles are fixed editions. Choose one explicitly on import. The source
URLs and document SHA-256 values live in [profiles.json](../umpire/profiles.json).
The lab's classifications are for educational review.

- [ICC Men's T20 World Cup 2024](https://images.icc-cricket.com/image/upload/prd/euhohq8vpgzi0urumg3y.pdf)
  Appendix D 3.4.4 to 3.4.6 uses the outer stump edges, ground and stump tops.
- [ICC Men's Test Match, October 2026](https://images.icc-cricket.com/image/upload/prd/a8114zro5tkioifz0jqg.pdf)
  Appendix D 3.4.4 to 3.4.6 includes the upper bail outline. The miniature
  models the measured top as a straight line across the wicket. The full
  contour of a curved bail is outside this approximation.

Both editions name HawkEye and VirtualEye for tracking, Real-Time Snickometer
and UltraEdge for sound, and Hot Spot cameras for heat in Appendix D 3.8.1.
The list is edition-specific. Third Umpire Lab is independent and has no
approval. It implements its own measurement and policy logic.

For a bounced ball the landing centre must avoid the leg-side exclusion.
An attempted shot requires impact in line, with an overlapping margin
preserving the on-field decision. The off side exception applies when the
umpire reports no genuine attempt. Misses reverse an out decision. Marginal
overlap at the wicket preserves the original. The distance restrictions at
3 m and above 2.5 m with less than 0.4 m from bounce to impact apply to the
supported in-line not-out branch. The model defers if the crossing estimate
straddles the hit/miss boundary with substantial mass on both sides. A similar
check at the impact line carries the timing term along the lateral velocity
and defers if the line matters to the ruling and the estimated in-line mass
is between 10 and 90 percent.

The reviewer can defer. A proposed change from not out to out can also be
declined with a recorded explanation. A marginal call cannot be flipped by
the interface. The supported subset assumes a complete legal delivery and
a known original call. Full toss projections, appeal procedure, review
allocation, boundary catches, broken-wicket exceptions, simultaneous contact
and other competition variants require separate review.
