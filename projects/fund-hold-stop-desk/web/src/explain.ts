import {
  alone, asked, burden, filesNeeded, judgePilot, MIN_FILES, needToFund, priceOfPromise, totalWeeks, waysOut,
  type Call, type CallKind, type Decision, type Move, type Price, type Short,
} from "./engine";
import type { Data, Slot, Work } from "./types";

export function money(n: number): string {
  const a = Math.abs(n), sign = Math.round(n) < 0 ? "-" : "";
  if (a >= 999_500) return `${sign}$${(a / 1e6).toFixed(2)}M`;
  if (a >= 1000) return `${sign}$${Math.round(a / 1000)}k`;
  return `${sign}$${Math.round(a)}`;
}
export const perFile = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toFixed(2)}`;
export const num = (n: number) => (Math.round(n * 10) / 10).toLocaleString("en-US");
/** Weeks a team has, rounded down so that a team just short never looks as if it had enough. */
export const room = (n: number) => Math.floor(Math.max(0, n) * 10 + 1e-6) / 10;
export const wks = (n: number) => `${num(n)} ${num(n) === "1" ? "week" : "weeks"}`;
export const list = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);

export const CALLS: Record<CallKind, { tag: string; head: string }> = {
  nofit: { tag: "Does not fit", head: "Fixed for a date, but does not fit" },
  fund: { tag: "Fund now", head: "Fund this quarter" },
  span: { tag: "Start now", head: "Start now, done next quarter" },
  next: { tag: "Fund next", head: "Fund next quarter" },
  hold: { tag: "Hold", head: "Hold: pays, but not yet" },
  other: { tag: "Other design", head: "Not needed: another design was chosen" },
  stop: { tag: "Stop", head: "Stop: does not pay on the evidence" },
  out: { tag: "Taken out", head: "Taken out by you" },
};
export const ORDER = Object.keys(CALLS) as CallKind[];
export const SLOT: Record<Slot, string> = { now: "this quarter", next: "next quarter", span: "both quarters", none: "not done" };

const provider = (d: Data, c: Decision, need: string) =>
  d.work.find((w) => (w.name === need || w.optionOf === need) && c.shown.slots[w.name] !== "none")?.name;

function valueLine(d: Data, c: Decision, w: Work): string {
  const v = money(c.model.counted[w.name]);
  if (w.evidence === "pilot") return c.model.counted[w.name] > 0 ? `The pilot backs at least ${v} a year.` : "The pilot backs nothing yet.";
  if (!w.claim) return "";
  return w.evidence === "finance" ? `Finance measured ${v} a year.` : `Counted at ${v} a year, ${d.settings.estimatePct}% of the estimate.`;
}

export function repairs(c: Decision, w: Work): { weeks: number; stopped: number } | null {
  const l = w.fixes ? c.model.loss[w.fixes] : undefined;
  if (!l || !w.removes) return null;
  return { weeks: (Object.values(l.weeks).reduce((a, b) => a + b, 0) * w.removes) / 100, stopped: (l.stopped * w.removes) / 100 };
}

export function reason(d: Data, c: Decision, k: Call): string {
  const w = d.work.find((x) => x.name === k.name)!;
  const out: string[] = [];
  const r = repairs(c, w);
  switch (k.call) {
    case "nofit":
      return c.short.length ? shortLine(c.short) : "It clashes with something else that is fixed.";
    case "fund":
    case "span":
    case "next": {
      if (w.mustBy) out.push(`The date is fixed: due ${w.mustBy === 1 ? "this" : "next"} quarter.`);
      if (c.model.locks[w.name] === "promise") out.push("You promised it.");
      if (k.call === "next") out.push(w.needs ? `Waits for ${provider(d, c, w.needs) ?? w.needs} to finish.` : "The weeks earn more elsewhere this quarter.");
      const v = valueLine(d, c, w);
      if (v) out.push(v);
      if (r) out.push(`Gives back ${wks(r.weeks)} of engineer time and ${num(r.stopped)} hours of funding time a quarter.`);
      const opens = d.work.filter((x) => x.needs && (x.needs === w.name || x.needs === w.optionOf) && c.shown.slots[x.name] !== "none");
      if (opens.length) out.push(`Opens the way for ${list(opens.map((x) => x.name))}.`);
      return out.join(" ");
    }
    case "hold": {
      if (k.ref) return `Waits for ${provider(d, c, k.ref) ?? k.ref}, which this plan does not finish in time.`;
      const slots: Slot[] = (w.quarters === 2 ? ["span"] : w.needs ? ["next"] : ["now", "next"]) as Slot[];
      const paying = slots.filter((s) => alone(w, s, c.model) > 0);
      const only = slots.length > 1 && paying.length === 1 ? "Only pays if it is done this quarter, but" : "Pays for itself, but";
      const tight = paying.map((s) => d.teams.map((t) => {
        const quarters = s === "span" ? [0, 1] : [s === "now" ? 0 : 1];
        const need = (w.weeks[t.name] ?? 0) / w.quarters;
        const left = Math.min(...quarters.map((q) => c.shown.rooms[q][t.name] - c.shown.used[q][t.name]));
        return need > left + 1e-6 ? `${t.name} has ${wks(room(left))} left of the ${num(need)} it needs` : "";
      }).filter(Boolean));
      if (tight.length && tight.every((t) => t.length)) return `${only} ${list(tight[0])}${paying.length > 1 ? ", and next quarter is full too" : ""}.`;
      return `${only} it adds less than the work above.`;
    }
    case "other":
      return `${k.ref} solves the same problem and leaves the whole plan worth more.`;
    case "out":
      return "The plan is made without it.";
    case "stop": {
      if (k.overlap) return "Would pay alone, but adds nothing on top of the plan.";
      const p = d.pilots.find((x) => x.work === w.name);
      if (w.evidence === "pilot" && p) {
        const j = judgePilot(p);
        if (j.tooFew) return `The pilot has fewer than ${MIN_FILES} cases on one side. That proves nothing yet.`;
        if (j.low <= 0) return `The pilot does not prove a saving: somewhere between ${perFile(j.low)} and ${perFile(j.high)} a case.`;
      }
      const cash = w.cashOnce + w.cashYear;
      const gains: string[] = [];
      if (c.model.counted[w.name] || !r) gains.push(`${money(c.model.counted[w.name])} a year${w.evidence === "estimate" && w.claim ? ` (${d.settings.estimatePct}% of the estimate)` : ""}`);
      if (r) gains.push(`the ${wks(r.weeks)} of engineer time and ${num(r.stopped)} hours of funding time it gives back a quarter`);
      return `${list(gains).replace(/^the/, "The")} ${r ? "do" : "does"} not cover ${wks(totalWeeks(w))} of work${cash ? ` and ${money(cash)} cash in the first year` : ""} within ${d.settings.horizon * 3} months.`;
    }
  }
}

export const shortLine = (s: Short[]) =>
  s.map((x) => `${x.team} needs ${wks(x.need)} ${x.quarter === 1 ? "this" : "next"} quarter and has ${num(room(x.have))}.`).join(" ");

export const moveLine = (m: Move) => `${m.name}: ${SLOT[m.from]} → ${SLOT[m.to]}`;

export function priceLine(d: Data, c: Decision, name: string, p: Price): string {
  if (p.ok) {
    if (!p.moves.length) return "It is already in the plan. A yes costs nothing.";
    const lost = p.moves.filter((m) => m.name !== name);
    return `A yes this quarter costs ${p.exact ? "" : "roughly "}${money(p.cost)} over ${d.settings.horizon * 3} months.${lost.length ? "" : " Nothing else moves."}`;
  }
  if (p.why === "needs") return `Cannot be done this quarter. ${provider(d, c, p.needs) ?? p.needs} has to be finished first.`;
  if (p.why === "room") return `Cannot be done this quarter. ${shortLine(p.short)}`;
  return "Cannot be done this quarter. It clashes with something you already promised.";
}

/** What would turn a no into a yes. */
export function reopenLine(d: Data, c: Decision, name: string): string {
  const w = d.work.find((x) => x.name === name)!;
  if (c.model.locks[name] === "out") return "";
  if (c.plan.ok && !c.plan.exact) return "There are too many combinations to work this out.";
  const v = needToFund(d, c.model.locks, name);
  if (Number.isNaN(v)) return "There are too many combinations to work this out.";
  if (v === null) return "No value would get it into these two quarters: the weeks or the work it waits for are not there.";
  const p = d.pilots.find((x) => x.work === name);
  if (c.plan.ok && c.plan.slots[name] !== "none") {
    if (w.mustBy || c.model.locks[name] === "promise") return "";
    return v < 1000 ? "It would stay in even if it earned nothing beyond what it repairs." : `It stays in the plan as long as it is worth ${money(v)} a year. It is counted at ${money(c.model.counted[name])}.`;
  }
  if (w.evidence === "pilot" && p) {
    const head = `The plan takes it once the pilot proves ${money(v)} a year, or ${perFile(v / p.casesYear)} a case.`;
    const n = filesNeeded(p, v);
    if (n === null) return `${head} Its average is ${perFile(judgePilot(p).perCase)}, so more cases alone will not do it.`;
    if (2 * n > p.casesYear) return `${head} At today's average that takes about ${n.toLocaleString("en-US")} cases a side, more than a year of cases. The tool itself has to get better.`;
    return `${head} At today's average that takes about ${n.toLocaleString("en-US")} cases a side.`;
  }
  return `The plan takes it at ${money(v)} a year. It is counted at ${money(c.model.counted[name])}.`;
}

export function totals(d: Data, c: Decision) {
  const sum = (r: Record<string, number>) => Object.values(r).reduce((a, b) => a + b, 0);
  const want = asked(d);
  return { want, asked: sum(want), have: roomTotal(c.shown.rooms[0]) };
}

/** The sum of the weeks as each team's line shows them, so that a reader who adds them up gets this figure. */
export const roomTotal = (r: Record<string, number>) => Object.values(r).reduce((a, n) => a + room(n), 0);

export const afterCosts = (d: Data) =>
  d.settings.contract ? `after cash, engineer time and ${money(d.settings.contract)} for contract engineers` : "after cash and engineer time";

export function lostTo(d: Data, team: string): number {
  return (d.incidents.reduce((a, i) => a + (i.team === team ? i.hours : 0), 0) / 40) * (13 / d.settings.logWeeks);
}

export function ceoNote(d: Data, c: Decision): string {
  const months = d.settings.horizon * 3, t = totals(d, c), b = burden(d);
  const out: string[] = [];
  const of = (kind: CallKind) => c.calls.filter((k) => k.call === kind);
  out.push("Technology plan for this quarter", "");
  out.push(`Everything asked for would take ${num(t.asked)} engineer-weeks this quarter if it all started now. After keeping systems running and handling incidents, the teams have ${num(t.have)}.`);
  if (c.plan.ok) out.push(`The plan below is worth ${money(c.plan.value)} over ${months} months, ${afterCosts(d)}.`);
  else {
    out.push(`This plan does not fit what is fixed. ${shortLine(c.short)}`);
    const [best] = waysOut(d, c.model.locks);
    out.push(best ? `The best single way out: ${best.label.charAt(0).toLowerCase()}${best.label.slice(1)}.` : "No single change mends it.");
  }
  const heads: [CallKind, string][] = [
    ["nofit", "FIXED, BUT DOES NOT FIT"], ["fund", "FUND THIS QUARTER"], ["span", "START NOW, DONE NEXT QUARTER"], ["next", "FUND NEXT QUARTER"],
    ["hold", "HOLD"], ["other", "ANOTHER DESIGN WAS CHOSEN"], ["stop", "STOP"], ["out", "TAKEN OUT"],
  ];
  for (const [kind, head] of heads) {
    if (!of(kind).length) continue;
    out.push("", head);
    for (const k of of(kind)) out.push(`- ${k.name}. ${reason(d, c, k)}`);
  }
  if (c.plan.ok) {
    const refused = c.calls.filter((k) => ["next", "hold", "stop"].includes(k.call))
      .map((k) => d.work.find((w) => w.name === k.name)!).sort((x, y) => y.claim - x.claim).slice(0, 3);
    if (refused.length) out.push("", "THE PRICE OF A YES THIS QUARTER");
    for (const w of refused) {
      const p = priceOfPromise(d, c.model.locks, w.name, c.plan);
      out.push(`- ${w.name}. ${priceLine(d, c, w.name, p)}`);
      if (p.ok) for (const m of p.moves) if (m.name !== w.name) out.push(`    ${moveLine(m)}`);
    }
  }
  const soft = d.work.filter((w) => w.evidence === "estimate" && w.claim && c.shown.slots[w.name] !== "none");
  out.push("", "WHAT THIS RESTS ON");
  if (c.plan.ok && !c.plan.exact) out.push("- There were too many combinations to search them all. A better plan may exist.");
  out.push(soft.length
    ? `- ${list(soft.map((w) => w.name))} ${soft.length > 1 ? "rest" : "rests"} on an estimate, counted at ${d.settings.estimatePct}%.`
    : "- No funded work rests on an estimate alone.");
  if (b.causes[0]) out.push(`- ${b.causes[0].name} took ${num(b.causes[0].hours)} of ${num(b.hours)} engineer hours lost to incidents, and stopped funding for ${num(b.causes[0].stopped)} hours.`);
  return out.join("\n") + "\n";
}
