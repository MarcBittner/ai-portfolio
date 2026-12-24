import { addBusinessDays, businessDaysBetween, localDate } from "./calendar";
import { explainClock, runClock, waitByHolder, type ClockResult, type ClockStep } from "./clock";
import { LEVELS } from "./parse";
import { ALL_RULES, type Contract, type Level, type ProviderTerms, type ReportRow, type RuleId, type Ticket } from "./types";

export interface Choices {
  /** The day the review is held, as a date in the contract's time zone. */
  today: string;
  /** Points of the contract we stop arguing, for every ticket. */
  dropped: Set<RuleId>;
  /** Tickets on which we accept the provider's figure. */
  conceded: Set<string>;
}

/** How one ticket enters the monthly count; null when it is not in it. */
type View = { level: Level; met: boolean } | null;
const same = (a: View, b: View) => (!a || !b ? a === b : a.level === b.level && a.met === b.met);

export interface TicketReview {
  number: string;
  title: string;
  ticket: Ticket;
  reported: ReportRow | null;
  /** The clock with every rule of the contract applied. */
  contract: ClockResult;
  /** The same clock without the points given up: what we still claim. */
  claimed: ClockResult;
  steps: ClockStep[];
  /** Minutes in the report that their own way of counting does not give. */
  unexplained: number;
  rules: RuleId[];
  favour: "us" | "provider";
  conceded: boolean;
  /** Still changes the count after the points and tickets given up. */
  standing: boolean;
  counts: { reported: View; contract: View };
  waits: Record<string, number>;
}

export interface Tally {
  met: number;
  total: number;
  percent: number | null;
  tier: number;
  credit: number;
  failed: boolean;
  lowVolume: boolean;
}

export interface LevelReview {
  level: Level;
  required: number | null;
  reported: Tally;
  contract: Tally;
}

export interface PointReview {
  rule: RuleId;
  tickets: number;
  creditWithout: number;
  dropped: boolean;
}

export type Decision = "dispute" | "too-late" | "correct" | "accept";

export interface ProviderReview {
  terms: ProviderTerms;
  levels: LevelReview[];
  offered: number;
  due: number;
  gain: number;
  decision: Decision;
  deadline: string;
  daysLeft: number;
  tickets: TicketReview[];
  points: PointReview[];
  /** ladder[k] is the credit still due in the worst case where the provider wins back k tickets. */
  ladder: number[];
  /** Priorities that have now failed often enough for an improvement plan. */
  plan: Level[];
  /** The part of `plan` that the provider's own figures do not show. */
  planHidden: Level[];
  unjudged: { number: string; why: string }[];
  gaps: { number: string; title: string; waited: number; target: number; byHolder: Record<string, number> }[];
}

type Counts = Record<string, { met: number; total: number }>;

function count(views: View[]): Counts {
  const out: Counts = {};
  for (const v of views) if (v) bump(out, v, 1);
  return out;
}
function bump(counts: Counts, v: NonNullable<View>, by: number) {
  const c = (counts[v.level] ??= { met: 0, total: 0 });
  c.total += by;
  if (v.met) c.met += by;
}

function tally(terms: ProviderTerms, level: Level, counts: Counts): Tally {
  const { met, total } = counts[level] ?? { met: 0, total: 0 };
  const credits = terms.levels[level]?.credits ?? [];
  const lowVolume = !!terms.lowVolume && total > 0 && total < terms.lowVolume.below;
  const excused = total === 0 || (lowVolume && total - met <= terms.lowVolume!.missesAllowed);
  // Compared as met * 100 < below * total, so 90 % exactly is never lost to rounding.
  const tier = excused ? undefined : credits.find((t) => met * 100 < t.below * total);
  return {
    met,
    total,
    percent: total ? (met / total) * 100 : null,
    tier: tier?.percent ?? 0,
    credit: (terms.monthlyFee * (tier?.percent ?? 0)) / 100,
    failed: !!tier,
    lowVolume,
  };
}

function creditFor(terms: ProviderTerms, counts: Counts): number {
  const sum = LEVELS.reduce((s, l) => s + (terms.levels[l] ? tally(terms, l, counts).tier : 0), 0);
  return Math.round(terms.monthlyFee * Math.min(sum, terms.capPercent)) / 100;
}

function viewUnder(ticket: Ticket, reported: View, terms: ProviderTerms, contract: Contract, rules: Set<RuleId>): View {
  const theirs = runClock(ticket, terms, contract, new Set());
  const ours = runClock(ticket, terms, contract, rules);
  const view: View = ours.counted ? { level: ours.level, met: ours.met } : null;
  if (!reported) return view && (view.met || rules.has("missing")) ? view : null;
  if (!theirs.counted) return rules.has("not-countable") ? null : reported;
  const theirView: View = { level: theirs.level, met: theirs.met };
  return same(view, theirView) && !same(theirView, reported) && !rules.has("arithmetic") ? reported : view;
}

/** Whom a change to the count helps: a miss that becomes a success, or leaves the count, helps the provider. */
function favours(reported: View, view: View): "us" | "provider" {
  return (!reported || !reported.met) && (!view || view.met) ? "provider" : "us";
}

const LADDER_STEPS = 12;
const LADDER_WORK = 60_000;

function ladder(terms: ProviderTerms, counts: Counts, changes: { from: View; to: View }[]): number[] {
  const kinds = new Map<string, { from: View; to: View; n: number }>();
  for (const c of changes) {
    const key = JSON.stringify([c.from, c.to]);
    const kind = kinds.get(key);
    if (kind) kind.n++;
    else kinds.set(key, { ...c, n: 1 });
  }
  const list = [...kinds.values()];
  const now: Counts = structuredClone(counts);
  const out: number[] = [];
  let work = 0;
  let worst = Infinity;
  const walk = (i: number, left: number) => {
    if (work > LADDER_WORK) return;
    if (left === 0) {
      work++;
      worst = Math.min(worst, creditFor(terms, now));
      return;
    }
    if (i === list.length) return;
    const { from, to, n } = list[i];
    const most = Math.min(n, left);
    for (let k = 0; k <= most; k++) {
      if (from) bump(now, from, -k);
      if (to) bump(now, to, k);
      walk(i + 1, left - k);
      if (from) bump(now, from, k);
      if (to) bump(now, to, -k);
    }
  };
  for (let k = 0; k <= Math.min(changes.length, LADDER_STEPS); k++) {
    worst = Infinity;
    walk(0, k);
    if (work > LADDER_WORK) break;
    out.push(worst);
    if (worst === 0) break;
  }
  return out;
}

export function reviewProvider(
  terms: ProviderTerms,
  contract: Contract,
  history: Map<string, Ticket>,
  report: ReportRow[],
  choices: Choices,
): ProviderReview {
  const every = new Set(ALL_RULES);
  const rowOf = new Map(report.filter((r) => r.provider === terms.name).map((r) => [r.number, r]));
  const asView = (r: ReportRow | null): View => (r && terms.levels[r.level] ? { level: r.level, met: r.met } : null);

  const unjudged: ProviderReview["unjudged"] = [];
  const judged: { ticket: Ticket; row: ReportRow | null; full: View; favour: "us" | "provider" }[] = [];
  const fixed: View[] = [];
  for (const row of rowOf.values()) {
    const why = history.has(row.number) ? history.get(row.number)!.unusable : "it is not in the ticket history";
    if (!why) continue;
    unjudged.push({ number: row.number, why });
    fixed.push(asView(row));
  }
  const inAnyReport = new Set(report.map((r) => r.number));
  for (const ticket of history.values()) {
    if (ticket.unusable) {
      const group = ticket.events.filter((e) => e.field === "assignment_group").pop()?.value ?? "";
      const done = ticket.events.some((e) => e.field === "state" && (e.value === "Resolved" || e.value === "Closed") && localDate(contract.timezone, e.at).startsWith(contract.month));
      if (done && terms.groups.includes(group) && !inAnyReport.has(ticket.number)) unjudged.push({ number: ticket.number, why: `${ticket.unusable}, and it is not in the report` });
      continue;
    }
    const row = rowOf.get(ticket.number) ?? null;
    const full = viewUnder(ticket, asView(row), terms, contract, every);
    if (!row && !full) continue;
    judged.push({ ticket, row, full, favour: favours(asView(row), full) });
  }

  const viewOf = (j: (typeof judged)[number], dropped: Set<RuleId>, conceded: Set<string>): View => {
    // What helps the provider is never held back, so a claim cannot rest on an error we know of.
    if (j.favour === "provider") return j.full;
    if (conceded.has(j.ticket.number)) return asView(j.row);
    return viewUnder(j.ticket, asView(j.row), terms, contract, new Set(ALL_RULES.filter((r) => !dropped.has(r))));
  };
  const viewsWith = (dropped: Set<RuleId>) => judged.map((j) => viewOf(j, dropped, choices.conceded));

  const kept = new Set(ALL_RULES.filter((r) => !choices.dropped.has(r)));
  const views = viewsWith(choices.dropped);
  const reportedCounts = count([...rowOf.values()].map(asView));
  const counts = count([...fixed, ...views]);
  const offered = creditFor(terms, reportedCounts);
  const due = creditFor(terms, counts);

  const tickets: TicketReview[] = [];
  const gaps: ProviderReview["gaps"] = [];
  judged.forEach((j, i) => {
    const { ticket, row, full, favour } = j;
    const clock = runClock(ticket, terms, contract, every);
    if (clock.counted && clock.met) {
      const byHolder = waitByHolder(ticket, clock, terms);
      const waited = Object.values(byHolder).reduce((a, b) => a + b, 0);
      if (waited > clock.target) gaps.push({ number: ticket.number, title: ticket.title, waited, target: clock.target, byHolder });
    }
    const reported = asView(row);
    if (same(reported, full)) return;
    const { lenient, steps: walked } = explainClock(ticket, terms, contract);
    const rules: RuleId[] = [];
    if (!row) rules.push("missing");
    else if (!lenient.counted) rules.push("not-countable");
    else if (!same({ level: lenient.level, met: lenient.met }, reported)) rules.push("arithmetic");
    // A report harder on them than the contract was not made by the lenient count, so that walk explains nothing.
    const tooHard = favour === "provider" && clock.counted && rules.includes("arithmetic");
    const steps = tooHard ? [] : walked;
    rules.push(...steps.map((s) => s.rule));
    tickets.push({
      number: ticket.number,
      title: ticket.title,
      ticket,
      reported: row,
      contract: clock,
      claimed: favour === "us" ? runClock(ticket, terms, contract, kept) : clock,
      steps,
      unexplained: row && lenient.counted && !tooHard ? Math.round(row.minutes - lenient.minutes) : 0,
      rules,
      favour,
      conceded: favour === "us" && choices.conceded.has(ticket.number),
      standing: !same(reported, views[i]),
      counts: { reported, contract: full },
      waits: waitByHolder(ticket, clock, terms),
    });
  });
  // Tickets that carry a credit come first; the order stays put while points are given up.
  const fullCounts = count([...fixed, ...judged.map((j) => j.full)]);
  const worth = new Map(tickets.map((t) => [t, tally(terms, t.contract.level, fullCounts).credit]));
  tickets.sort(
    (a, b) =>
      Number(a.favour === "provider") - Number(b.favour === "provider") ||
      worth.get(b)! - worth.get(a)! ||
      a.contract.level.localeCompare(b.contract.level) ||
      a.number.localeCompare(b.number),
  );
  gaps.sort((a, b) => b.waited / b.target - a.waited / a.target);

  const points: PointReview[] = [];
  for (const rule of ALL_RULES) {
    const withRule = viewsWith(new Set([...choices.dropped].filter((r) => r !== rule)));
    const without = viewsWith(new Set([...choices.dropped, rule]));
    const changed = withRule.filter((v, i) => !same(v, without[i])).length;
    const dropped = choices.dropped.has(rule);
    if (changed || dropped) points.push({ rule, tickets: changed, creditWithout: creditFor(terms, count([...fixed, ...without])), dropped });
  }

  const contested = judged
    .map((j, i) => ({ from: views[i], to: asView(j.row), favour: j.favour }))
    .filter((c) => c.favour === "us" && !same(c.from, c.to));

  const levels = LEVELS.filter((l) => terms.levels[l]).map((level) => ({
    level,
    required: terms.levels[level]!.credits.at(-1)?.below ?? null,
    reported: tally(terms, level, reportedCounts),
    contract: tally(terms, level, counts),
  }));
  const reaches = (l: LevelReview, t: Tally) =>
    t.failed && terms.planAfter !== null && (terms.failedMonthsBefore[l.level] ?? 0) + 1 >= terms.planAfter;
  const plan = levels.filter((l) => reaches(l, l.contract)).map((l) => l.level);
  const planHidden = levels.filter((l) => reaches(l, l.contract) && !reaches(l, l.reported)).map((l) => l.level);

  const deadline = addBusinessDays(terms.calendar, terms.reportReceived, terms.disputeDays);
  const gain = due - offered;
  const claim = gain > 0 || (gain === 0 && planHidden.length > 0);
  return {
    terms,
    levels,
    offered,
    due,
    gain,
    decision: claim ? (choices.today > deadline ? "too-late" : "dispute") : gain < 0 ? "correct" : "accept",
    deadline,
    daysLeft: businessDaysBetween(terms.calendar, choices.today, deadline),
    tickets,
    points,
    ladder: ladder(terms, counts, contested),
    plan,
    planHidden,
    unjudged,
    gaps,
  };
}

const URGENCY: Decision[] = ["dispute", "correct", "too-late", "accept"];

export function reviewAll(contract: Contract, history: Map<string, Ticket>, report: ReportRow[], choices: (provider: string) => Choices) {
  return contract.providers
    .map((p) => reviewProvider(p, contract, history, report, choices(p.name)))
    .sort(
      (a, b) =>
        URGENCY.indexOf(a.decision) - URGENCY.indexOf(b.decision) ||
        a.deadline.localeCompare(b.deadline) ||
        Math.abs(b.gain) - Math.abs(a.gain),
    );
}
