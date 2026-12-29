// Independent browser calculation for the supported bounced LBW subset.
function browserRule(c, flight, profile) {
  const [half, stump, bail, radius] = c.wicket;
  const top = stump + (profile.top === "bails" ? bail : 0);
  const [x,,z] = flight.target;
  const dx = Math.max(0, Math.abs(x)-half);
  const dz = Math.max(0, z-top, -z);
  const distance = Math.hypot(dx, dz);
  const wicket = distance === 0 ? "hitting" : distance <= radius ? "umpire's call" : "missing";
  const contact = flight.impact[0];
  let outcome = "out";
  if (flight.pitch[0] < -half || wicket === "missing" ||
      (Math.abs(contact)>half+radius && (contact<0 || c.attempt))) outcome = "not out";
  else if (wicket === "umpire's call" ||
      (Math.abs(contact)>half && (contact<0 || c.attempt))) outcome = c.original;
  else if (c.original === "not out" && Math.abs(contact)<=half &&
           (flight.impact[1]>=3 || (flight.impact[1]>2.5 && flight.pitch[1]-flight.impact[1]<.4)))
    outcome = "not out";
  return {outcome,wicket};
}
