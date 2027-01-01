// One week of events drawn from a prepared release: one try per shop and day.
export const GROUPS = ["own", "shared", "forgetful", "old_computer", "terminal"];
export const DAYS = ["2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"];

function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// A few hundred moments a day are enough, and reusing the strings keeps 1,200 runs quick.
const MOMENTS = DAYS.map((day) => Array.from({ length: 360 }, (_, i) => {
  const at = Date.parse(`${day}T07:00:00Z`) + i * 30000;
  return [new Date(at).toISOString(), new Date(at + 20000).toISOString()];
}));

export function draw(release, seed) {
  const rand = random(seed);
  const shops = {};
  const events = [];
  let shop = 0, attempt = 0;
  GROUPS.forEach((group, g) => {
    for (const arm of ["new", "old"]) {
      const share = release[`p_${arm}`][g];
      for (let i = 0; i < release[arm][g]; i++) {
        const id = `s${++shop}`;
        shops[id] = [group, arm];
        const getsIn = rand() < share;
        for (let d = 0; d < DAYS.length; d++) {
          const down = release.fault?.day === d && rand() < release.fault.share;
          const ok = !down && rand() < (getsIn ? 0.97 : 0.15);
          const [from, to] = MOMENTS[d][Math.floor(rand() * 360)];
          const a = `a${++attempt}`;
          events.push({ name: "started", shop: id, group, arm, attempt: a, received: from });
          if (ok) events.push({ name: "signed_in", shop: id, group, arm, attempt: a, received: to });
        }
      }
    }
  });
  const filed = { written: "2026-12-16", groups: GROUPS.map((id) => ({ id })), shops };
  return { filed, events };
}
