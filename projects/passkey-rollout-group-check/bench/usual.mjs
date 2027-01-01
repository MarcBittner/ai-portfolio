// What release tools usually do out of the box: one success figure for all traffic, new
// against old on the same days, stop when the new one is more than 2 points lower.
const MIN_TRIES = 200;
const MAX_FALL = 0.02;

export function usual(events) {
  const tries = new Map();
  for (const e of events) {
    let t = tries.get(e.attempt);
    if (!t) tries.set(e.attempt, (t = { arm: e.arm, day: e.received.slice(0, 10) }));
    if (e.name === "signed_in") t.done = Date.parse(e.received);
    else if (e.name === "started") t.started = Date.parse(e.received);
    else if (e.name === "fallback_password") t.fellBack = true;
  }
  const sum = { new: [0, 0], old: [0, 0] };
  let firstDay;
  for (const t of tries.values()) {
    sum[t.arm][0] += 1;
    if (t.done !== undefined && !t.fellBack && !(t.done - t.started > 120000)) sum[t.arm][1] += 1;
    if (t.arm === "new" && (firstDay === undefined || t.day < firstDay)) firstDay = t.day;
  }
  let dayOne = 0;
  for (const t of tries.values()) if (t.arm === "new" && t.day === firstDay) dayOne += 1;
  const share = (arm) => sum[arm][1] / sum[arm][0];
  return {
    verdict: share("new") < share("old") - MAX_FALL ? "stop" : "go",
    total: [Math.round(1000 * share("old")) / 10, Math.round(1000 * share("new")) / 10],
    enough_after_one_day: dayOne >= MIN_TRIES,
  };
}
