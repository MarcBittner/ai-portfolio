// The whole check, in one file and without packages: the page runs it at each press,
// and the tests and the 1,200 prepared runs run this same file in Node.

const ALPHA = 0.05;
const SLOW_MS = 2 * 60 * 1000;
const DAY_MS = 24 * 3600 * 1000;

export const GROUP_WORDS = {
  own: ["Own computer or phone", "use their own computer or phone"],
  shared: ["One counter computer shared by several people", "share one counter computer"],
  forgetful: ["Browser that forgets everything when closed", "use a browser that forgets everything when closed"],
  old_computer: ["Older computer that cannot hold a passkey", "have an older computer that cannot hold a passkey"],
  terminal: ["Browser built into a payment terminal", "sign in on the browser of a payment terminal"],
};
const label = (id) => GROUP_WORDS[id]?.[0] ?? id;
const said = (id) => GROUP_WORDS[id]?.[1] ?? `are in the group ${id}`;

/* The z for a two-sided range when `parts` ranges share the 5% (Bonferroni). */
export function zFor(parts) {
  const tail = ALPHA / parts / 2;
  let lo = 0, hi = 10;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (upperTail(mid) > tail) lo = mid;
    else hi = mid;
  }
  return lo;
}

// A standard series for the error function, error under 1e-7.
function upperTail(x) {
  const t = 1 / (1 + 0.3275911 * (x / Math.SQRT2));
  const poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))));
  return (poly * Math.exp(-(x * x) / 2)) / 2;
}

function wilson(k, n, z) {
  const p = k / n, zz = z * z;
  const mid = (p + zz / (2 * n)) / (1 + zz / n);
  const half = (z / (1 + zz / n)) * Math.sqrt((p * (1 - p)) / n + zz / (4 * n * n));
  return [mid - half, mid + half];
}

/* Newcombe's range for the difference of two shares, new minus old. */
export function newcombe(k1, n1, k2, n2, z) {
  const p1 = k1 / n1, p2 = k2 / n2;
  const [l1, u1] = wilson(k1, n1, z);
  const [l2, u2] = wilson(k2, n2, z);
  const d = p1 - p2;
  return [d - Math.hypot(p1 - l1, u2 - p2), d + Math.hypot(u1 - p1, p2 - l2)];
}

function wordFor(k1, n1, k2, n2, z, limit) {
  if (!n1 || !n2) return "cannot tell yet";
  const [lo, hi] = newcombe(k1, n1, k2, n2, z);
  if (hi < 0 && k1 / n1 - k2 / n2 <= -limit + 1e-9) return "broken";
  return lo > -limit ? "fine" : "cannot tell yet";
}

// How many trial shops it takes to say fine or broken, if they keep getting in at the share seen.
function shopsToDecide(share, from, k2, n2, z, limit) {
  for (let n = Math.max(from, 1); n <= 5000; n++) {
    if (wordFor(share * n, n, k2, n2, z, limit) !== "cannot tell yet") return n;
  }
  return null;
}

function refuse(what, filed) {
  throw new Error(`${what} is not in the file written on ${filed.written ?? "an earlier day"}. The check uses only what is in it.`);
}

/* For each shop: did it get in on its first try of the day, on most of its days? */
export function shopResults(events, filed) {
  const groups = new Set(filed.groups.map((g) => g.id));
  for (const [shop, [group]] of Object.entries(filed.shops)) {
    if (!groups.has(group)) refuse(`The group "${group}" of shop ${shop}`, filed);
  }
  const attempts = new Map();
  const days = new Set();
  for (const e of events) {
    if (!groups.has(e.group)) refuse(`The group "${e.group}"`, filed);
    if (!Object.hasOwn(filed.shops, e.shop)) refuse(`The shop ${e.shop}`, filed);
    let a = attempts.get(e.attempt);
    if (!a) attempts.set(e.attempt, (a = { shop: e.shop, at: {} }));
    // Only the collector's clock is read. A repeat keeps the earliest arrival.
    const t = Date.parse(e.received);
    if (!(a.at[e.name] <= t)) a.at[e.name] = t;
    days.add(Math.floor(t / DAY_MS));
  }

  const perShop = new Map();
  for (const [id, a] of attempts) {
    const { started, signed_in: done, fallback_password: fellBack } = a.at;
    const when = Math.min(...Object.values(a.at));
    const good = done !== undefined && fellBack === undefined && !(done - started > SLOW_MS);
    const day = Math.floor(when / DAY_MS);
    let mine = perShop.get(a.shop);
    if (!mine) perShop.set(a.shop, (mine = new Map()));
    const d = mine.get(day);
    const t = { when, id, good };
    if (!d) mine.set(day, { first: t, last: t });
    else {
      if (when < d.first.when || (when === d.first.when && id < d.first.id)) d.first = t;
      if (when > d.last.when || (when === d.last.when && id > d.last.id)) d.last = t;
    }
  }

  const window = [...days].sort((x, y) => x - y);
  const out = {};
  for (const [shop, mine] of perShop) {
    const seen = [...mine.keys()].sort((x, y) => x - y);
    let counted = seen.length;
    const goodDays = seen.filter((d) => mine.get(d).first.good).length;
    const lastDay = seen[seen.length - 1];
    // A shop that failed and then vanished gave up: its silent days are not good days.
    if (!mine.get(lastDay).last.good) counted += window.filter((d) => d > lastDay).length;
    out[shop] = { good: goodDays * 2 > counted };
  }
  return out;
}

const isoPlus = (date, days) => new Date(Date.parse(date) + days * DAY_MS).toISOString().slice(0, 10);
const daysBetween = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / DAY_MS);
export const spoken = (date) =>
  new Date(date).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "long", timeZone: "UTC" }).replace(",", "");

function median(values) {
  const v = [...values].sort((x, y) => x - y);
  if (!v.length) return null;
  return (v[Math.floor((v.length - 1) / 2)] + v[Math.ceil((v.length - 1) / 2)]) / 2;
}

function speedFigure(record) {
  const took = (from, to) => median(record.releases
    .filter((r) => r.what === "released" && r.date > from && r.date <= to)
    .map((r) => daysBetween(r.code_finished, r.date)));
  const half = isoPlus(record.today, -90);
  return { before: took(isoPlus(record.today, -180), half), now: took(half, record.today) };
}

function peopleLine(record, choice, verdict) {
  const { owner, stand_in: standIn, today } = record;
  const mine = record.releases.filter((r) => r.by === standIn).sort((a, b) => a.date.localeCompare(b.date));
  const last = mine[mine.length - 1];
  const since = last ? daysBetween(last.date, today) : null;
  const did = last?.what === "put_back" ? "put a release back" : "released this service";
  const stale = since === null || since > choice.stand_in_days;
  const step = verdict === "go" ? "do tomorrow's step" : "do the next release step, or put this one back,";
  let line = `${owner} owns this service. ${standIn} `;
  if (!stale) line += `stands in and last ${did} ${since} days ago.`;
  else {
    line += since === null ? "is named as stand-in, but has never released it or put it back" : `is named as stand-in, but last ${did} ${since} days ago`;
    line += `: let ${standIn} ${step} with ${owner} alongside.`;
  }
  return { line, stand_in_days_since: since };
}

export function judge({ events, filed, record, choice, next }) {
  if (!["all", "not_shared", "password_first"].includes(next)) throw new Error("Unknown choice of who gets it next.");
  const limit = choice.worst_fall_points / 100;
  const z = zFor(filed.groups.length);
  const results = shopResults(events, filed);

  const cells = new Map(filed.groups.map((g) => [g.id, { new: [0, 0], old: [0, 0] }]));
  for (const [shop, { good }] of Object.entries(results)) {
    const [group, arm] = filed.shops[shop];
    const cell = cells.get(group)[arm];
    cell[0] += 1;
    if (good) cell[1] += 1;
  }

  let trial = null;
  const groups = filed.groups.map(({ id }) => {
    const [n1, k1] = cells.get(id).new;
    const [n2, k2] = cells.get(id).old;
    const untried = next === "password_first" && id === "shared";
    const gets = !(next === "not_shared" && id === "shared");
    const row = {
      id, name: label(id), gets, untried, shops: n1, old_shops: n2,
      old: n2 ? Math.round((100 * k2) / n2) : null,
      new: n1 && !untried ? Math.round((100 * k1) / n1) : null,
      word: untried ? "cannot tell yet" : wordFor(k1, n1, k2, n2, z, limit),
      range: n1 && n2 && !untried ? newcombe(k1, n1, k2, n2, z).map((x) => Math.round(100 * x)) : null,
      need: null,
    };
    if (untried && n2) trial = { group: id, shops: shopsToDecide(k2 / n2, 1, k2, n2, z, limit), days: 5 };
    else if (row.word === "cannot tell yet" && n2) {
      const n = shopsToDecide(n1 ? k1 / n1 : k2 / n2, n1, k2, n2, z, limit);
      row.need = n === null ? null : n - n1;
    }
    return row;
  });

  const going = groups.filter((g) => g.gets);
  const broken = going.filter((g) => g.word === "broken" && !g.untried);
  const unsure = going.filter((g) => g.word === "cannot tell yet");
  const verdict = broken.length ? "stop" : unsure.length ? "not_yet" : "go";

  let sentence, speedLine;
  if (verdict === "stop") {
    const worst = broken.reduce((a, b) => (a.new - a.old <= b.new - b.old ? a : b));
    sentence = `Stop: shops that ${said(worst.id)} get in on the first try ${worst.new} times in 100, before ${worst.old}.`;
    speedLine = `The speed does not count yet: its quality figure fell for ${broken.length === 1 ? "one group" : `${broken.length} groups`}.`;
  } else if (verdict === "go") {
    sentence = `Go: all ${going.length} groups that get it next held up.`;
    speedLine = "The speed counts for these shops: their quality figure held in every group.";
  } else if (unsure.some((g) => g.untried)) {
    sentence = "Not yet: no shop has tried the password-first version on a shared computer, so there is nothing to judge it by.";
    speedLine = "The speed does not count yet: one group has not tried what it would get.";
  } else {
    sentence = `Not yet: too few shops that ${said(unsure[0].id)} to tell whether they are fine.`;
    speedLine = "The speed does not count yet: its quality figure cannot be read for every group.";
  }

  const total = {};
  for (const arm of ["new", "old"]) {
    let n = 0, k = 0;
    for (const g of going) { n += cells.get(g.id)[arm][0]; k += cells.get(g.id)[arm][1]; }
    total[arm] = n ? k / n : null;
  }

  let waiting = null;
  if (next === "not_shared") {
    const shops = Object.values(filed.shops).filter(([g]) => g === "shared").length;
    waiting = { shops, owner: record.owner, look_again: isoPlus(record.today, choice.look_again_days) };
  }

  return {
    verdict, sentence, groups, total, trial, waiting,
    speed: { ...speedFigure(record), counts: verdict === "go", line: speedLine },
    people: peopleLine(record, choice, verdict),
  };
}
