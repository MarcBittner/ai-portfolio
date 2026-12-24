import { JOB_KEYS, readClear } from "./jobs";
import { interval, pairsNeeded } from "./stats";
import type { Dataset, Estimate, Job, JobOrUnread, Room, Row, Rules, Scope } from "./types";

export const MIN_PAIRS = 6;
const YEAR = 12;
/** With five refunds expected, seeing none happens by chance less than once in a hundred. */
const EXPECTED_REFUNDS = 5;
const MAX_LEAKED = 0.2;
const GROUPS: JobOrUnread[] = [...JOB_KEYS, "unread"];
const PARTS = ["newBuyers", "existing", "otherProducts", "refunds", "fees"] as const;
type Part = (typeof PARTS)[number];
export type Split = Record<Part | "running", number>;

export interface Fault { code: "refund-gap" | "leak" | "part-month" | "broken-pair" | "thin" | "empty"; blocks: boolean; text: string }
export interface Call { kind: "ship" | "ship-part" | "stop" | "keep-testing" | "cannot-tell" | "no-call"; scope: Scope; value: number; estimate: Estimate; pairsNeeded: number | null; /** Where a loss is proven, whatever the call for the rest. */ losing: (Room | Job)[] }
export interface Stay { bought: number; stayed: number }
interface PairMoney { room: Room | null; /** Dollars a year, change town minus holdout town. */ value: Record<JobOrUnread, Record<Part, number>> }

export interface Analysis {
  /** What a signup dashboard shows: extra new buyers a month across the network, and the lift on the holdout (null if it had none). */
  signups: { perMonth: number; percent: number | null };
  whole: Estimate;
  parts: Split;
  rooms: Record<Room, Estimate>;
  /** By buyer, before the running cost, which is paid per town. */
  jobs: Record<JobOrUnread, Estimate>;
  stays: Record<JobOrUnread | "all", Record<"change" | "holdout", Stay>>;
  months: { month: string; buyers: number; money: number }[];
  testMonths: string[];
  unreadShare: number; jobsOpen: boolean; hasRooms: boolean; hasAnswers: boolean;
  partConfidence: number;
  leftOut: string[];
  faults: Fault[];
  call: Call;
  basis: { pairs: PairMoney[]; runCost: number; networkTowns: number; confidence: number };
}

const THIN: Estimate = { pairs: 0, mean: 0, lo: 0, hi: 0, sd: 0, perTown: 0, state: "thin" };
export const EVERYWHERE: Scope = { towns: "all", jobs: "all" };
const isWhole = (s: Scope) => s.towns === "all" && s.jobs === "all";
const count = (n: number, thing: string) => `${n} ${thing}${n === 1 ? "" : "s"}`;
const share = (a: number, b: number) => (b ? a / b : 0);

export const jobOf = (business: string, d: Dataset, read: Record<string, Job>): JobOrUnread =>
  (Object.hasOwn(read, business) ? read[business] : null) ?? readClear(Object.hasOwn(d.answers, business) ? d.answers[business] : "") ?? "unread";

/**
 * The yearly money for one rollout: these towns, these buyers, scaled from the test pairs to the network.
 * The running cost is paid per town, so leaving buyers out does not lower it.
 */
export function checkScope(a: Pick<Analysis, "basis" | "partConfidence">, scope: Scope, runCost = a.basis.runCost): Estimate {
  const { pairs, networkTowns, confidence } = a.basis;
  const jobs = scope.jobs === "all" ? GROUPS : scope.jobs;
  const inScope = pairs.filter((p) => scope.towns === "all" || p.room === scope.towns);
  if (inScope.length < MIN_PAIRS || !jobs.length) return { ...THIN, pairs: inScope.length };
  const perPair = inScope.map((p) => jobs.reduce((s, j) => s + PARTS.reduce((t, k) => t + p.value[j][k], 0), 0) - runCost * YEAR);
  const r = interval(perPair, (isWhole(scope) ? confidence : a.partConfidence) / 100);
  const scale = networkTowns * (inScope.length / pairs.length);
  // Cents are summed as floats: a hair either side of zero is zero.
  const near = (x: number) => (Math.abs(x) < 1e-6 ? 0 : x);
  const lo = near(r.lo), hi = near(r.hi);
  return { pairs: inScope.length, perTown: r.mean, sd: r.sd, mean: r.mean * scale, lo: lo * scale, hi: hi * scale, state: lo > 0 ? "win" : hi < 0 ? "loss" : "open" };
}

/** Where the money of one scope comes from. The parts add up to its estimate. */
export function splitMoney(a: Pick<Analysis, "basis">, scope: Scope): Split {
  const { pairs, runCost, networkTowns } = a.basis;
  const jobs = scope.jobs === "all" ? GROUPS : scope.jobs;
  const inScope = pairs.filter((p) => scope.towns === "all" || p.room === scope.towns);
  const scale = share(networkTowns, pairs.length);
  const parts = Object.fromEntries(PARTS.map((k) => [k, scale * inScope.reduce((s, p) => s + jobs.reduce((t, j) => t + p.value[j][k], 0), 0)])) as Record<Part, number>;
  return { ...parts, running: -runCost * YEAR * scale * inScope.length };
}

function refundGap(rows: Row[], testMonths: string[], armOf: (r: Row) => string): Fault | null {
  const look = (set: Row[], where: string): string | null => {
    const charges = set.filter((r) => r.type === "charge"), refunds = set.filter((r) => r.type === "refund");
    if (!refunds.length) return null;
    const last = refunds.reduce((m, r) => (r.date > m ? r.date : m), "");
    const before = charges.filter((r) => r.date <= last).length;
    const due = (charges.length - before) * share(refunds.length, before);
    if (due >= EXPECTED_REFUNDS) return `Refunds${where} stop on ${last}, but charges go on. About ${Math.round(due)} refunds are missing.`;
    for (const m of testMonths) {
      if (refunds.some((r) => r.date.startsWith(m))) continue;
      const here = charges.filter((r) => r.date.startsWith(m)).length;
      const missing = here * share(refunds.length, charges.length - here);
      if (missing >= EXPECTED_REFUNDS) return `There is not one refund${where} in ${m}. About ${Math.round(missing)} were due.`;
    }
    return null;
  };
  return ["", "change", "holdout"].reduce<Fault | null>((found, arm) => {
    if (found) return found;
    const text = look(arm ? rows.filter((r) => armOf(r) === arm) : rows, arm ? ` in the ${arm} towns` : "");
    return text ? { code: "refund-gap", blocks: true, text } : null;
  }, null);
}

export function analyse(d: Dataset, rules: Rules, read: Record<string, Job>): Analysis {
  const { change } = d;
  const faults: Fault[] = [];
  const townInfo = new Map(d.towns.map((t) => [t.town, t]));
  const rows = d.rows.filter((r) => townInfo.has(r.town));
  const charges = rows.filter((r) => r.type === "charge");

  const lastDay = new Map<string, number>();
  for (const r of charges) {
    const m = r.date.slice(0, 7);
    lastDay.set(m, Math.max(lastDay.get(m) ?? 0, +r.date.slice(8)));
  }
  let months = [...lastDay.keys()].sort();
  const final = months.at(-1);
  const earlier = months.slice(0, -1).map((m) => lastDay.get(m)!);
  if (final && final >= change.firstMonth && earlier.length && lastDay.get(final)! < Math.min(...earlier) - 3) {
    months = months.slice(0, -1);
    faults.push({ code: "part-month", blocks: false, text: `Billing for ${final} stops on day ${lastDay.get(final)}, so that month is left out.` });
  }
  const testMonths = months.filter((m) => m >= change.firstMonth);
  const preMonths = months.filter((m) => m < change.firstMonth);
  if (!testMonths.length) faults.push({ code: "empty", blocks: true, text: `There are no charges for a whole month from ${change.firstMonth} on.` });

  const pairNames = [...new Set(d.towns.map((t) => t.pair))];
  const whole = pairNames.filter((p) => ["change", "holdout"].every((arm) => d.towns.some((t) => t.pair === p && t.arm === arm)));
  if (whole.length < pairNames.length) faults.push({ code: "broken-pair", blocks: false, text: `${count(pairNames.length - whole.length, "pair")} left out: a town has no partner.` });

  const leaks = new Map<string, number>();
  if (change.offerPrice !== null) {
    for (const r of charges) {
      const t = townInfo.get(r.town)!;
      if (t.arm === "holdout" && r.product === change.product && r.cents === Math.round(change.offerPrice * 100) && testMonths.includes(r.date.slice(0, 7)) && whole.includes(t.pair)) leaks.set(r.town, (leaks.get(r.town) ?? 0) + 1);
    }
  }
  const leakedPairs = new Set([...leaks.keys()].map((t) => townInfo.get(t)!.pair));
  if (leaks.size) {
    const blocks = leakedPairs.size > whole.length * MAX_LEAKED;
    const list = [...leaks].slice(0, 4).map(([t, n]) => `${t} (${n})`).join(", ");
    faults.push({ code: "leak", blocks, text: `The $${change.offerPrice} offer was charged in ${count(leaks.size, "holdout town")}: ${list}${leaks.size > 4 ? " and more" : ""}. ${blocks ? "Too many pairs are spoiled for a call." : `${count(leakedPairs.size, "pair")} left out.`}` });
  }
  const pairs = whole.filter((p) => !leakedPairs.has(p));
  if (pairs.length < MIN_PAIRS) faults.push({ code: "thin", blocks: true, text: `Only ${count(pairs.length, "usable pair")}. A call needs at least ${MIN_PAIRS}.` });
  const gap = refundGap(rows.filter((r) => months.includes(r.date.slice(0, 7))), testMonths, (r) => townInfo.get(r.town)!.arm);
  if (gap) faults.unshift(gap);

  // What a month is worth in the yearly figure: tested months once, the last one again for the rest of the year,
  // and the average month before the test taken off, so two towns that started apart are not read as a win.
  const counted = testMonths.slice(-YEAR);
  const weight = new Map<string, number>();
  preMonths.forEach((m) => weight.set(m, -YEAR / preMonths.length));
  counted.forEach((m, i) => weight.set(m, i === counted.length - 1 ? 1 + YEAR - counted.length : 1));

  const firstCharge = new Map<string, string>(), firstTested = new Map<string, string>(), testedIn = new Set<string>();
  const home = new Map<string, string>();
  for (const r of charges) {
    const m = r.date.slice(0, 7);
    if (!firstCharge.has(r.business) || m < firstCharge.get(r.business)!) firstCharge.set(r.business, m);
    if (r.product !== change.product) continue;
    testedIn.add(`${m} ${r.business}`);
    home.set(r.business, r.town);
    if (!firstTested.has(r.business) || m < firstTested.get(r.business)!) firstTested.set(r.business, m);
  }
  const isNew = (b: string) => (firstCharge.get(b) ?? "") >= change.firstMonth;
  const group = new Map<string, JobOrUnread>();
  const groupOf = (b: string) => group.get(b) ?? (group.set(b, jobOf(b, d, read)), group.get(b)!);

  const index = new Map(pairs.map((p, i) => [p, i]));
  const blank = () => Object.fromEntries(GROUPS.map((j) => [j, Object.fromEntries(PARTS.map((k) => [k, 0]))])) as PairMoney["value"];
  const money: PairMoney[] = pairs.map((p) => {
    const fills = d.towns.filter((t) => t.pair === p).map((t) => t.fill);
    const fill = fills.every((f) => f !== null) ? (fills as number[]).reduce((a, b) => a + b, 0) / fills.length : null;
    return { room: fill === null ? null : fill >= rules.fullAt ? "full" : "room", value: blank() };
  });
  const lift = new Map(months.map((m) => [m, 0]));
  const buyers = new Map(testMonths.map((m) => [m, 0]));
  const charged = Object.fromEntries(GROUPS.map((j) => [j, 0])) as Record<JobOrUnread, number>;

  for (const r of rows) {
    const t = townInfo.get(r.town)!, i = index.get(t.pair), m = r.date.slice(0, 7);
    if (i === undefined || !lift.has(m)) continue;
    const sign = t.arm === "change" ? 1 : -1, w = sign * (weight.get(m) ?? 0), j = groupOf(r.business), v = money[i].value[j];
    const dollars = r.cents / 100;
    let net: number;
    if (r.type === "charge") {
      const fee = (dollars * rules.cardPercent) / 100 + rules.cardFixed;
      v[r.product !== change.product ? "otherProducts" : isNew(r.business) ? "newBuyers" : "existing"] += w * dollars;
      v.fees -= w * fee;
      net = dollars - fee;
      if (m >= change.firstMonth) charged[j] += dollars;
    } else {
      const fee = r.type === "dispute" ? rules.disputeFee : 0;
      v.refunds -= w * dollars;
      v.fees -= w * fee;
      net = -dollars - fee;
    }
    lift.set(m, lift.get(m)! + sign * net);
  }

  const stays = Object.fromEntries(["all", ...GROUPS].map((j) => [j, { change: { bought: 0, stayed: 0 }, holdout: { bought: 0, stayed: 0 } }])) as Analysis["stays"];
  const joined = { change: 0, holdout: 0 };
  for (const [b, m] of firstTested) {
    const t = townInfo.get(home.get(b)!)!, at = testMonths.indexOf(m);
    if (!isNew(b) || at < 0 || !index.has(t.pair)) continue;
    joined[t.arm]++;
    buyers.set(m, buyers.get(m)! + (t.arm === "change" ? 1 : -1));
    if (at === testMonths.length - 1) continue;
    for (const s of [stays.all[t.arm], stays[groupOf(b)][t.arm]]) {
      s.bought++;
      if (testedIn.has(`${testMonths[at + 1]} ${b}`)) s.stayed++;
    }
  }

  const sum = (r: Record<string, number>) => Object.values(r).reduce((a, b) => a + b, 0);
  const hasRooms = money.length > 0 && money.every((p) => p.room !== null);
  const hasAnswers = Object.values(d.answers).some((x) => x.trim());
  const planned = (hasRooms ? 2 : 0) + (hasAnswers ? JOB_KEYS.length : 0);
  // Looking at five parts gives luck five chances, so the parts share the error the whole test may make.
  const partConfidence = 100 - (100 - rules.confidence) / Math.max(1, planned);
  const base = { basis: { pairs: money, runCost: change.runCost, networkTowns: rules.networkTowns, confidence: rules.confidence }, partConfidence };
  const scale = share(rules.networkTowns, pairs.length);

  const wholeTest = checkScope(base, EVERYWHERE);
  const rooms = { room: checkScope(base, { towns: "room", jobs: "all" }), full: checkScope(base, { towns: "full", jobs: "all" }) };
  const jobs = Object.fromEntries(GROUPS.map((j) => [j, checkScope(base, { towns: "all", jobs: [j] }, 0)])) as Analysis["jobs"];
  const unreadShare = share(charged.unread, sum(charged));
  const jobsOpen = hasAnswers && unreadShare * 100 <= rules.unreadMax;
  const preLift = share(preMonths.reduce((s, m) => s + lift.get(m)!, 0), preMonths.length);

  return {
    ...base, whole: wholeTest, rooms, jobs, stays, testMonths, unreadShare, jobsOpen, hasRooms, hasAnswers, faults,
    signups: { perMonth: share(joined.change - joined.holdout, testMonths.length) * scale, percent: joined.holdout ? (joined.change / joined.holdout - 1) * 100 : null },
    parts: splitMoney(base, EVERYWHERE),
    months: testMonths.map((month) => ({ month, buyers: buyers.get(month)! * scale, money: (lift.get(month)! - preLift) * scale - change.runCost * rules.networkTowns })),
    leftOut: pairNames.filter((p) => !pairs.includes(p)),
    call: decide(base, wholeTest, rooms, jobs, jobsOpen, faults, rules),
  };
}

function decide(base: Pick<Analysis, "basis" | "partConfidence">, whole: Estimate, rooms: Analysis["rooms"], jobs: Analysis["jobs"], jobsOpen: boolean, faults: Fault[], rules: Rules): Call {
  const losing = jobsOpen ? JOB_KEYS.filter((j) => jobs[j].state === "loss") : [];
  const lostRooms = (["room", "full"] as const).filter((r) => rooms[r].state === "loss");
  const result = (kind: Call["kind"], scope = EVERYWHERE, estimate = whole, needed: number | null = null): Call =>
    ({ kind, scope, estimate, value: kind === "ship" || kind === "ship-part" ? estimate.mean : 0, pairsNeeded: needed, losing: kind === "no-call" ? [] : [...lostRooms, ...losing] });
  if (faults.some((f) => f.blocks)) return result("no-call");

  const worthIt = whole.state === "win" && whole.mean >= rules.minWin;
  if (!worthIt || losing.length || lostRooms.length) {
    const jobSets: Scope["jobs"][] = losing.length ? ["all", GROUPS.filter((j) => !losing.includes(j as Job))] : ["all"];
    const cuts = (["room", "full", "all"] as const).flatMap((towns) => jobSets.map((j): Scope => ({ towns, jobs: j }))).filter((s) => !isWhole(s));
    const best = cuts.map((scope) => ({ scope, e: checkScope(base, scope) }))
      .filter(({ e }) => e.state === "win" && e.mean >= rules.minWin && (whole.state !== "win" || e.mean > whole.mean + 1e-6))
      .reduce<{ scope: Scope; e: Estimate } | null>((a, b) => (a && a.e.mean >= b.e.mean - 1e-6 ? a : b), null);
    if (best) return result("ship-part", best.scope, best.e);
  }
  if (whole.state === "loss" || whole.hi < rules.minWin) return result("stop");
  if (worthIt) return result("ship");
  if (whole.state === "win") return result("keep-testing");
  const size = rules.minWin / rules.networkTowns;
  const needed = size > 0 ? pairsNeeded(whole.sd, size, rules.confidence / 100) : null;
  return result(needed !== null && needed * 2 > rules.networkTowns ? "cannot-tell" : "keep-testing", EVERYWHERE, whole, needed);
}

const same = (a: Row, b: Row) => a.date === b.date && a.town === b.town && a.business === b.business && a.product === b.product && a.type === b.type && a.cents === b.cents;

/** Adds a late billing file. Rows already there are counted once; a row that contradicts one stops the load. */
export function addRows(d: Dataset, rows: Row[]): { data: Dataset; fresh: Row[]; added: number; repeated: number } {
  const known = new Map(d.rows.map((r) => [r.id, r]));
  const fresh: Row[] = [];
  for (const r of rows) {
    const old = known.get(r.id);
    if (!old) { known.set(r.id, r); fresh.push(r); } else if (!same(old, r)) throw new Error(`Row ${r.id} is already loaded with different contents. Nothing was added.`);
  }
  return { data: { ...d, rows: [...d.rows, ...fresh] }, fresh, added: fresh.length, repeated: rows.length - fresh.length };
}
