import type { Claim, Finding, GroupMeans, Row, Standard, Step, Verdict } from "./types";

export const MIN_GROUP = 5;
export const RECENT_WEEKS = 4;

// One-sided 95% points of Student's t, which bound a two-sided 90% range.
const T95 = [6.314, 2.92, 2.353, 2.132, 2.015, 1.943, 1.895, 1.86, 1.833, 1.812, 1.796, 1.782, 1.771, 1.761, 1.753,
  1.746, 1.74, 1.734, 1.729, 1.725, 1.721, 1.717, 1.714, 1.711, 1.708, 1.706, 1.703, 1.701, 1.699, 1.697];

export const tQuantile95 = (df: number) => T95[Math.min(T95.length, Math.max(1, Math.floor(df))) - 1];

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
const mean = (xs: number[]) => sum(xs) / xs.length;
const variance = (xs: number[]) => sum(xs.map((x) => (x - mean(xs)) ** 2)) / (xs.length - 1);
// `+ 0` turns -0 into 0, which would print as "-0".
export const whole = (x: number) => Math.round(x) + 0;

interface Period { items: number; good: number; minutes: number }
interface Person { group: "regular" | "lapsed" | "none"; before: Period; now: Period; early: boolean }

function period(rows: Row[]): Period {
  const items = sum(rows.map((r) => r.items));
  return { items, good: items - sum(rows.map((r) => r.returned)), minutes: sum(rows.map((r) => r.minutes)) };
}

const usedWell = (r: Row, s: Standard) => r.items > 0 && r.ai > 0 && (r.ai / r.items) * 100 >= s.share;

function readPerson(rows: Row[], start: number, last: number, s: Standard): Person {
  const recent = rows.filter((r) => r.week > last - RECENT_WEEKS);
  const worked = recent.filter((r) => r.items > 0).length;
  const met = recent.filter((r) => usedWell(r, s)).length;
  const tried = rows.some((r) => r.week >= start && r.ai > 0);
  return {
    group: worked > 0 && met >= Math.min(s.weeks, worked) ? "regular" : tried ? "lapsed" : "none",
    before: period(rows.filter((r) => r.week < start)),
    now: period(recent),
    early: rows.some((r) => r.week < start && r.ai > 0),
  };
}

function means(people: Person[]): GroupMeans {
  const per = (f: (p: Person) => number) => mean(people.map(f));
  return {
    n: people.length,
    minutesBefore: per((p) => p.before.minutes / p.before.items),
    minutesNow: per((p) => p.now.minutes / p.now.items),
    returnedBefore: per((p) => 100 * (1 - p.before.good / p.before.items)),
    returnedNow: per((p) => 100 * (1 - p.now.good / p.now.items)),
    goodBefore: per((p) => p.before.minutes / p.before.good),
    goodNow: per((p) => p.now.minutes / p.now.good),
    changes: people.map((p) => p.before.minutes / p.before.good - p.now.minutes / p.now.good),
  };
}

/** Steps between whole-number running totals, so that the printed steps always add up. */
function steps(running: [string, number][]): Step[] {
  const out: Step[] = [];
  running.forEach(([label, value], i) => {
    out.push({ label, hours: whole(value) - (i ? whole(running[i - 1][1]) : 0) + 0 });
  });
  return out;
}

export const STEP_LABELS = {
  claimed: "Claimed by the teams",
  twice: "Same work claimed twice",
  log: "Gap between claim and work log",
  common: "Colleagues without AI got faster too",
  returned: "Work sent back to redo",
  unsure: "Not enough proof to count",
  holds: "Holds up",
};

function analyseTask(claims: Claim[], rows: Row[], last: number, s: Standard): Finding {
  const { task, team, start, connector } = claims[0];
  const claimed = sum(claims.map((c) => c.hours));
  const largest = Math.max(...claims.map((c) => c.hours));

  const byPerson = new Map<string, Row[]>();
  for (const r of rows) {
    const list = byPerson.get(r.person);
    if (list) list.push(r);
    else byPerson.set(r.person, [r]);
  }
  const all = [...byPerson.values()].map((r) => readPerson(r, start, last, s)).filter((p) => p.now.items > 0);
  // Without a finished item in both periods, or with AI use before the start, there is no before and after to compare.
  const measurable = (p: Person) => !p.early && p.before.good > 0 && p.now.good > 0;
  const group = (g: Person["group"]) => all.filter((p) => p.group === g);
  const [regular, lapsed, none] = [group("regular"), group("lapsed"), group("none")];
  const users = regular.filter(measurable);
  const others = none.filter(measurable);

  const itemsEach = (people: Person[]) => (people.length ? mean(people.map((p) => p.now.good)) : 0);
  const base = {
    task, team, claims, start, connector, claimed,
    regular: regular.length, lapsed: lapsed.length, notStarted: none.length,
    leftOut: [...regular, ...none].filter((p) => !measurable(p)).length,
    itemsLapsed: itemsEach(lapsed), itemsNotStarted: itemsEach(none),
    users: users.length >= MIN_GROUP ? means(users) : null,
    others: others.length >= MIN_GROUP ? means(others) : null,
    goodItems: sum(users.map((p) => p.now.good)),
    trend: [...new Set(rows.map((r) => r.week))].sort((a, b) => a - b).map((week) => {
      const w = rows.filter((r) => r.week === week && r.items > 0);
      return { week, people: w.length, users: w.filter((r) => usedWell(r, s)).length };
    }),
  };

  const first = rows.length ? rows.reduce((a, r) => Math.min(a, r.week), Infinity) : last;
  let why = "";
  if (last - start + 1 < RECENT_WEEKS) why = `Started in week ${start}. It needs four full weeks after the start.`;
  else if (first >= start) why = "No week was logged before the start, so there is nothing to compare with.";
  else if (users.length < MIN_GROUP) {
    why = `Only ${users.length} regular users can be measured. It takes ${MIN_GROUP}.`;
  } else if (others.length < MIN_GROUP) {
    why = `Only ${others.length} colleagues without AI can be measured. It takes ${MIN_GROUP} to compare with.`;
  }
  if (why || !base.users || !base.others) {
    return {
      ...base, verdict: "unjudged", reason: why, holds: 0, low: 0, high: 0, perItem: 0, perItemLow: 0, perItemHigh: 0,
      bridge: steps([[STEP_LABELS.claimed, claimed], [STEP_LABELS.twice, largest], [STEP_LABELS.unsure, 0]])
        .filter((b) => b.hours !== 0 || b.label !== STEP_LABELS.twice)
        .concat({ label: STEP_LABELS.holds, hours: 0 }),
    };
  }

  const [u, o] = [base.users, base.others];
  const rawUsers = u.minutesBefore - u.minutesNow;
  const rawOthers = o.minutesBefore - o.minutesNow;
  const net = mean(u.changes) - mean(o.changes);
  const [vu, vo] = [variance(u.changes) / u.n, variance(o.changes) / o.n];
  const se = Math.sqrt(vu + vo);
  // Welch: the two groups need not be equally spread.
  const df = se > 0 ? (vu + vo) ** 2 / (vu ** 2 / (u.n - 1) + vo ** 2 / (o.n - 1)) : 1;
  const half = se > 0 ? tQuantile95(df) * se : 0;
  const hours = (perItem: number) => (perItem * base.goodItems) / 60;

  const verdict: Verdict = net - half > 0 ? "proven" : net + half < 0 ? "costs" : "unproven";
  const counted = verdict === "unproven" ? 0 : hours(net);
  const running: [string, number][] = [
    [STEP_LABELS.claimed, claimed], [STEP_LABELS.twice, largest], [STEP_LABELS.log, hours(rawUsers)],
    [STEP_LABELS.common, hours(rawUsers - rawOthers)], [STEP_LABELS.returned, hours(net)],
  ];
  if (verdict === "unproven") running.push([STEP_LABELS.unsure, 0]);

  return {
    ...base, verdict, reason: explain(verdict, rawUsers, rawOthers, net),
    holds: whole(counted), low: verdict === "unproven" ? 0 : whole(hours(net - half)),
    high: verdict === "unproven" ? 0 : whole(hours(net + half)),
    perItem: net, perItemLow: net - half, perItemHigh: net + half,
    bridge: steps(running).filter((b, i) => i === 0 || b.hours !== 0 || b.label !== STEP_LABELS.twice)
      .concat({ label: STEP_LABELS.holds, hours: whole(counted) }),
  };
}

function explain(verdict: Verdict, rawUsers: number, rawOthers: number, net: number): string {
  const m = (x: number) => Math.abs(x).toFixed(1);
  const moved = (x: number) => (x >= 0 ? `${m(x)} minutes faster` : `${m(x)} minutes slower`);
  if (verdict === "proven") return `Regular users save ${m(net)} minutes per finished item more than colleagues without AI.`;
  if (verdict === "costs") {
    return rawUsers > rawOthers
      ? `Drafts are quicker, but so many come back that each finished item takes ${m(net)} minutes more.`
      : `Each finished item takes ${m(net)} minutes more than it does for colleagues without AI.`;
  }
  return `Regular users are ${moved(rawUsers)} per item, colleagues without AI ${moved(rawOthers)}. The gap could be chance.`;
}

export function analyse(claims: Claim[], rows: Row[], standard: Standard): Finding[] {
  const last = rows.reduce((a, r) => Math.max(a, r.week), 0);
  const byTask = new Map<string, Claim[]>();
  for (const c of claims) byTask.set(c.task, [...(byTask.get(c.task) ?? []), c]);
  const rowsOf = new Map<string, Row[]>();
  for (const r of rows) {
    const list = rowsOf.get(r.task);
    if (list) list.push(r);
    else rowsOf.set(r.task, [r]);
  }
  return [...byTask.entries()].map(([task, c]) => analyseTask(c, rowsOf.get(task) ?? [], last, standard));
}

export function totals(findings: Finding[]) {
  const order = Object.values(STEP_LABELS);
  const bridge = order.map((label) => ({
    label, hours: sum(findings.flatMap((f) => f.bridge.filter((b) => b.label === label).map((b) => b.hours))),
  }));
  const last = bridge[bridge.length - 1].hours;
  return {
    claimed: bridge[0].hours, holds: last, bridge,
    low: sum(findings.map((f) => f.low)), high: sum(findings.map((f) => f.high)),
    proven: findings.filter((f) => f.verdict === "proven").length,
  };
}
