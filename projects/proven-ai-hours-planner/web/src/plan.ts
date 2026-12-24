import { MIN_GROUP, whole } from "./rules";
import type { Action, Finding, Picked, Plan, PlanSettings } from "./types";

export const PER_SESSION = 10;
export const STOP_HOURS = 2;
export const MEASURE_HOURS = 2;

export function actionsFor(f: Finding, s: PlanSettings): Action[] {
  const base = { task: f.task, team: f.team, blocked: false };
  if (f.verdict === "costs") {
    return [{ ...base, id: `${f.task}|stop`, kind: "stop", cost: STOP_HOURS, people: f.regular, sessions: 1, gains: [-f.high] }];
  }
  if (f.verdict !== "proven") {
    const kind = f.verdict === "unproven" ? "rework" : "measure";
    return [{
      ...base, id: `${f.task}|${kind}`, kind, cost: kind === "rework" ? s.sessionHours : MEASURE_HOURS,
      people: f.regular, sessions: 1, gains: null,
    }];
  }

  const out: Action[] = [];
  const blocked = f.connector === "open";
  const add = (kind: "spread" | "winback", cost: number, people: number, items: number, stay: number) => {
    if (people <= 0) return;
    const sessions = Math.ceil(people / PER_SESSION);
    const each = (items * f.perItemLow * stay) / 60;
    out.push({
      ...base, id: `${f.task}|${kind}`, kind, cost, people, sessions, blocked,
      gains: Array.from({ length: sessions }, (_, i) => whole(Math.min((i + 1) * PER_SESSION, people) * each)),
    });
  };
  const aside = s.keepComparison ? MIN_GROUP : 0;
  add("spread", s.sessionHours, f.notStarted - aside, f.itemsNotStarted, f.regular / (f.regular + f.lapsed));
  add("winback", s.clinicHours, f.lapsed, f.itemsLapsed, s.comeBack / 100);
  return out;
}

const pick = (action: Action, sessions: number): Picked => ({
  action, sessions, cost: action.cost * sessions,
  people: action.kind === "spread" || action.kind === "winback" ? Math.min(action.people, sessions * PER_SESSION) : action.people,
  gain: action.gains ? action.gains[sessions - 1] : null,
});

interface Best { gain: number; used: number; picked: Picked[] }

/** Every affordable mix is weighed: best total first, then fewest hours. */
function best(actions: Action[], hours: number, musts: Set<string>): Best | null {
  let table: (Best | null)[] = Array.from({ length: hours + 1 }, () => ({ gain: 0, used: 0, picked: [] }));
  for (const a of actions) {
    table = table.map((_, h) => {
      let top: Best | null = musts.has(a.id) ? null : table[h];
      for (let n = 1; n <= a.sessions && a.cost * n <= h; n++) {
        const rest = table[h - a.cost * n];
        if (!rest) continue;
        const p = pick(a, n);
        const next = { gain: rest.gain + (p.gain ?? 0), used: rest.used + p.cost, picked: [...rest.picked, p] };
        if (!top || next.gain > top.gain || (next.gain === top.gain && next.used < top.used)) top = next;
      }
      return top;
    });
  }
  return table[hours];
}

export function makePlan(findings: Finding[], s: PlanSettings): Plan {
  const actions = findings.flatMap((f) => actionsFor(f, s));
  const wish = (a: Action) => s.overrides[a.id] ?? "auto";
  const open = actions.filter((a) => !a.blocked && wish(a) !== "skip" && (a.gains || wish(a) === "must"));
  const musts = open.filter((a) => wish(a) === "must");
  const mustHours = musts.reduce((sum, a) => sum + a.cost, 0);

  const found = best(open, s.hours, new Set(musts.map((a) => a.id)));
  const picked = found ? found.picked : musts.map((a) => pick(a, 1));
  picked.sort((a, b) => (b.gain ?? -1) - (a.gain ?? -1));
  const used = picked.reduce((sum, p) => sum + p.cost, 0);
  const gain = picked.reduce((sum, p) => sum + (p.gain ?? 0), 0);

  const left = actions.filter((a) => !picked.some((p) => p.action.id === a.id)).map((action) => {
    const reason = musts.length ? "Your own choices and the work above take up the hours."
      : picked.length ? "Other work brings more for the hours you have." : "That is more hours than you have.";
    let why = `Would bring ${action.gains?.[0]} hours for ${action.cost} of yours. ${reason}`;
    if (action.blocked) why = "Its connector is still in review. No training on it until the review is done.";
    else if (wish(action) === "skip") why = "You left it out.";
    else if (!action.gains) {
      why = action.kind === "rework"
        ? "No proven saving, so no number to rank it by."
        : "Cannot be judged yet, so no number to rank it by.";
    } else if (action.gains[action.gains.length - 1] <= 0) why = "Too few finished items to bring a whole hour.";
    return { action, why };
  });
  return { picked, left, used, gain, overspend: found ? 0 : mustHours - s.hours };
}

/** Hours the plan would gain if this task's connector review were done. */
export function waitingGain(findings: Finding[], s: PlanSettings, task: string): number {
  const cleared = findings.map((f) => (f.task === task ? { ...f, connector: "approved" as const } : f));
  return makePlan(cleared, s).gain - makePlan(findings, s).gain;
}

/** Hours given up by the reader's own choices. */
export function overrideCost(findings: Finding[], s: PlanSettings): number {
  return makePlan(findings, { ...s, overrides: {} }).gain - makePlan(findings, s).gain;
}
