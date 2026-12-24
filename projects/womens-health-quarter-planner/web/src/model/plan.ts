import { readClaim, readLaunch } from "./claim";
import { countedLift } from "./evidence";
import { DESKS, type Desk, type Launch, type Move, type Quarter, type Team } from "./types";

export const RULES = {
  releaseWeeks: 2,
  settleWeeks: 2,
  engineersPerLaunch: 4,
  submissionHours: 60,
  agencyWeeks: 20,
  failurePoints: 1,
  horizon: 60,
};

export const DESK_NAME: Record<Desk, string> = {
  science: "Science", clinical: "Clinical", privacy: "Privacy", regulatory: "Regulatory",
};

export type Step = "build" | Desk | "agency" | "release";
export type Cell = { step: Step } | { step: "wait"; on: string; behind: string[] };
export type Wait = { on: string; weeks: number; behind: string[] };
export type Row = {
  id: string;
  finish: number | null;
  inQuarter: boolean;
  stopped: boolean;
  medical: boolean;
  /** Members helped a month once it ships, whether or not it makes the quarter. */
  worth: number;
  cells: Cell[];
  waits: Wait[];
  why: string;
};
export type Outcome = { rows: Row[]; shipped: number; helped: number; refused: { move: Move; why: string }[] };

export const sameMove = (a: Move, b: Move) => JSON.stringify(a) === JSON.stringify(b);

const teamsOf = (m: Move) => (m.kind === "agents" ? [m.team] : m.kind === "people" ? [m.from, m.to] : []);

export function agentsProblem(t: Team): string {
  if (t.finishedWith <= t.finishedBefore) return `The pilot in ${t.id} finished no more work with agents than without.`;
  if (t.failedWith > t.failedBefore + RULES.failurePoints) {
    return `In the ${t.id} pilot, failed changes rose from ${t.failedBefore}% to ${t.failedWith}%. Faster code that breaks more often does not count as faster.`;
  }
  return "";
}

/** Why a move is not allowed on top of the moves before it, or "" when it is. */
export function problem(q: Quarter, before: Move[], m: Move): string {
  if (before.some((b) => sameMove(b, m))) return "Already decided.";
  if (before.length >= q.maxMoves) return `This quarter can absorb ${plural(q.maxMoves, "change")}. Take one back first, or raise the number under "Changes you can absorb".`;
  if (m.kind === "stop" || m.kind === "narrow" || m.kind === "first") {
    const l = q.launches.find((x) => x.id === m.launch);
    if (!l) return `There is no launch called ${m.launch}.`;
    if (before.some((b) => b.kind !== "agents" && b.kind !== "people" && b.launch === l.id && (b.kind === "stop" || m.kind === "stop"))) {
      return `${l.name} cannot be stopped and worked on in the same plan.`;
    }
    if (m.kind === "first" && before.some((b) => b.kind === "first")) return "Only one launch can be first in line.";
    if (m.kind === "narrow") {
      if (readLaunch(l).tier === "wellness") return `The wording of ${l.name} is not medical, so there is nothing to narrow.`;
      if (!l.narrowClaim.trim()) return `${l.name} has no narrower wording.`;
      if (readClaim(l.narrowClaim).tier === "medical") return `The narrower wording of ${l.name} is still medical.`;
    }
    return "";
  }
  const named = teamsOf(m);
  const teams = named.map((id) => q.teams.find((t) => t.id === id));
  if (teams.some((t) => !t)) return "That team does not exist.";
  const busy = named.find((id) => before.some((b) => teamsOf(b).includes(id)));
  if (busy) return `${busy} already takes one change this quarter. A second would put its delivery at risk.`;
  if (m.kind === "agents") return agentsProblem(teams[0]!);
  if (m.from === m.to) return "Choose two different teams.";
  if (!(Number.isInteger(m.count) && m.count > 0)) return "Move at least one engineer.";
  const from = teams[0]!;
  if (from.engineers - m.count < from.smallest) {
    return `${from.id} would have ${from.engineers - m.count} engineers. Its smallest safe size is ${from.smallest}.`;
  }
  return "";
}

type Work = { l: Launch; steps: { step: Step; left: number }[]; at: number; finish: number | null; row: Row };

const EPS = 1e-9;

export function run(q: Quarter, moves: Move[]): Outcome {
  const ok: Move[] = [];
  const refused: Outcome["refused"] = [];
  for (const m of moves) {
    const why = problem(q, ok, m);
    if (why) refused.push({ move: m, why });
    else ok.push(m);
  }
  const has = (kind: "stop" | "narrow" | "first", id: string) => ok.some((m) => m.kind === kind && m.launch === id);
  const agents = new Set(ok.flatMap((m) => (m.kind === "agents" ? [m.team] : [])));
  const teams = new Map(q.teams.map((t) => [t.id, t]));

  const work: Work[] = q.launches.map((l) => {
    const stopped = has("stop", l.id);
    const narrow = has("narrow", l.id);
    const medical = !narrow && readLaunch(l).tier === "medical";
    const t = teams.get(l.team)!;
    const pace = agents.has(l.team) ? t.finishedWith / t.finishedBefore : 1;
    const build = (l.healthWeeks + l.ordinaryWeeks / pace) * (1 + q.overrun / 100);
    const steps: Work["steps"] = [
      { step: "build", left: build },
      ...DESKS.map((d) => ({ step: d, left: l.review[d] + (d === "regulatory" && medical ? RULES.submissionHours : 0) })),
      { step: "agency", left: medical ? RULES.agencyWeeks : 0 },
      { step: "release", left: l.reach > 0 ? RULES.releaseWeeks : 0 },
    ];
    return {
      l, at: 0, finish: null, steps: steps.filter((s) => s.left > EPS),
      row: {
        id: l.id, finish: null, inQuarter: false, stopped, medical, cells: [], waits: [], why: "",
        worth: Math.round((l.reach * countedLift(l) * (narrow ? l.narrowKeeps / 100 : 1)) / 100),
      },
    };
  });
  const byId = new Map(work.map((w) => [w.l.id, w]));
  const line = [...work].filter((w) => !w.row.stopped).sort((a, b) => Number(has("first", b.l.id)) - Number(has("first", a.l.id)));
  for (const w of line) if (!w.steps.length) w.finish = 0;

  for (let week = 1; week <= RULES.horizon && line.some((w) => w.finish === null); week++) {
    const free = new Map<string, number>(DESKS.map((d) => [d, q.hours[d]]));
    for (const t of q.teams) {
      let n = t.engineers - t.live;
      for (const m of ok) {
        if (m.kind !== "people") continue;
        if (m.from === t.id) n -= m.count;
        if (m.to === t.id && week > RULES.settleWeeks) n += m.count;
      }
      free.set(`team ${t.id}`, Math.max(0, n));
    }
    const users = new Map<string, string[]>();
    const wait = (w: Work, on: string, behind: string[]) => {
      w.row.cells.push({ step: "wait", on, behind });
      let entry = w.row.waits.find((x) => x.on === on);
      if (!entry) w.row.waits.push((entry = { on, weeks: 0, behind: [] }));
      entry.weeks++;
      for (const b of behind) if (!entry.behind.includes(b)) entry.behind.push(b);
    };
    for (const w of line) {
      if (w.finish !== null) continue;
      const s = w.steps[w.at];
      if (w.l.needs && w.at === 0) {
        const dep = byId.get(w.l.needs);
        if (dep && !(dep.finish !== null && dep.finish < week)) {
          wait(w, "needs", [dep.l.id]);
          continue;
        }
      }
      let done = 1;
      if (s.step !== "agency" && s.step !== "release") {
        const key = s.step === "build" ? `team ${w.l.team}` : s.step;
        const left = free.get(key)!;
        done = Math.min(left, s.left, s.step === "build" ? RULES.engineersPerLaunch : Infinity);
        if (done <= EPS) {
          wait(w, key, users.get(key) ?? []);
          continue;
        }
        free.set(key, left - done);
        users.set(key, [...(users.get(key) ?? []), w.l.id]);
      }
      s.left -= done;
      w.row.cells.push({ step: s.step });
      if (s.left <= EPS && ++w.at === w.steps.length) w.finish = week;
    }
  }

  let shipped = 0;
  let helped = 0;
  for (const w of work) {
    const r = w.row;
    r.finish = r.stopped ? null : w.finish;
    r.inQuarter = r.finish !== null && r.finish <= q.weeks;
    if (r.inQuarter && w.l.reach > 0) {
      shipped++;
      helped += r.worth;
    }
    r.why = explain(w, byId);
  }
  return { rows: work.map((w) => w.row), shipped, helped, refused };
}

export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : word.endsWith("ch") ? "es" : "s"}`;
export const listNames = (a: string[]) => (a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);

export function waitText(x: Wait, name: (id: string) => string): string {
  const most = 3;
  const behind = listNames(x.behind.length > most + 1 ? [...x.behind.slice(0, most).map(name), `${x.behind.length - most} more`] : x.behind.map(name));
  if (x.on === "needs") return `waits ${plural(x.weeks, "week")} for ${behind} to be finished`;
  if (x.on.startsWith("team ")) return `waits ${plural(x.weeks, "week")} for engineers${behind ? `, who are on ${behind}` : ": the team has none free"}`;
  const desk = DESK_NAME[x.on as Desk];
  return `waits ${plural(x.weeks, "week")} for ${desk} review${behind ? `, behind ${behind}` : ": the desk has no hours"}`;
}

function explain(w: Work, byId: Map<string, Work>): string {
  if (w.row.stopped) return "Stopped for this quarter.";
  const name = (id: string) => byId.get(id)!.l.name;
  const dep = w.l.needs ? byId.get(w.l.needs) : undefined;
  if (dep && dep.finish === null) return `Never starts: it needs ${dep.l.name}, which is ${dep.row.stopped ? "stopped" : "never finished"}.`;
  const parts: string[] = [];
  if (w.row.medical) parts.push(`medical wording adds ${RULES.submissionHours} Regulatory hours and ${RULES.agencyWeeks} weeks at the agency`);
  for (const x of [...w.row.waits].sort((a, b) => b.weeks - a.weeks)) parts.push(waitText(x, name));
  if (!parts.length) return "It never waits. It takes as long as its own work.";
  const s = parts.join("; ");
  return s[0].toUpperCase() + s.slice(1) + ".";
}
