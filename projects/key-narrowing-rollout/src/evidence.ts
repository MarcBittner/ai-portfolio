import { sureOf, type Confidence } from "./confidence.ts";
import { ACTIONS, addPair, allowed, covers, sizeOf, widen, type Grant, type Pair, type Universe } from "./grants.ts";
import { proposeAction, type Offer } from "./propose.ts";

const DAY = 86_400_000;
export const WINDOW = { start: Date.UTC(2026, 8, 16), split: Date.UTC(2026, 10, 15), end: Date.UTC(2026, 11, 15) };
export type Window = typeof WINDOW;

export interface Shape { id: string; operation: string; kind: "query" | "mutation"; document: string; pairs: Pair[] }
export interface UsageRow { key: string; agent: string; hour: number; calls: number; shape: Shape }

export interface Line extends Grant { calls: number; sure: Confidence; example: string; operation: string; each: { resource: string; calls: number; days: number }[]; adds: string[] }
export interface Question { id: string; why: string; pairs: Pair[]; missed: boolean }
export interface AgentUse { name: string; calls: number; actions: string[]; pairs: number }
export type Advice = "narrow" | "ask" | "split" | "revoke";
export interface KeyAnalysis {
  key: string; couldDo: number; did: number; didToday: number; calls: number; lastUsed: number | null;
  agents: AgentUse[]; usedToday: string[]; proposal: Line[]; offers: Offer[]; search: "exact" | "greedy"; tried: number; goesAway: number;
  later: { calls: number; refused: number; pairs: Pair[]; examples: { at: number; operation: string; document: string; pairs: Pair[] }[] };
  questions: Question[]; advice: Advice; know: string;
}

const groupOf = (action: string, resource: string) => {
  const isPart = ACTIONS[action] ? ACTIONS[action] === "part" : resource.split("/").length >= 3;
  return isPart ? resource.slice(0, resource.lastIndexOf("/") + 1) : null;
};
const id = (p: Pair) => p.join(" ");

interface Seen { pair: Pair; calls: number; days: number[]; first: number; shape: Shape }
function tally(rows: UsageRow[], start: number) {
  const seen = new Map<string, Seen>();
  for (const r of rows) for (const pair of r.shape.pairs) {
    let s = seen.get(id(pair));
    if (!s) seen.set(id(pair), (s = { pair, calls: 0, days: [], first: r.hour, shape: r.shape }));
    s.calls += r.calls; s.first = Math.min(s.first, r.hour);
    s.days.push(Math.floor((r.hour - start) / DAY));
  }
  return seen;
}

export function propose(rows: UsageRow[], universe: Universe, window: { start: number; end: number; namesOnly?: boolean }) {
  const seen = [...tally(rows, window.start).values()];
  const lines: Line[] = [], offers: Offer[] = [];
  let search: "exact" | "greedy" = "exact", tried = 0;
  for (const action of [...new Set(seen.map((s) => s.pair[0]))].sort()) {
    const mine = seen.filter((s) => s.pair[0] === action);
    const existing = universe[action] ?? [];
    const p = proposeAction(action, mine.map((s) => ({ resource: s.pair[1], firstSeen: s.first, group: groupOf(action, s.pair[1]) })), existing, window);
    if (p.search === "greedy") search = "greedy";
    tried += p.tried; offers.push(...p.offers);
    for (const g of p.grants) {
      const inside = mine.filter((s) => covers(g, action, s.pair[1]));
      // A list is as sure as its least sure name; a wide line is judged as one thing.
      const sures = g.kind === "one" || g.kind === "list"
        ? inside.map((s) => sureOf(s.days, s.calls, window)).sort((a, b) => a.days - b.days)
        : [sureOf(inside.flatMap((s) => s.days), inside.reduce((n, s) => n + s.calls, 0), window)];
      lines.push({
        ...g, calls: inside.reduce((n, s) => n + s.calls, 0), sure: sures[0]!, example: inside[0]!.shape.document, operation: inside[0]!.shape.operation,
        each: inside.map((s) => ({ resource: s.pair[1], calls: s.calls, days: new Set(s.days).size })).sort((a, b) => a.resource.localeCompare(b.resource)),
        adds: existing.filter((r) => covers(g, action, r) && !inside.some((s) => s.pair[1] === r)),
      });
    }
  }
  return { lines, offers, search, tried };
}

export const grantsOf = (lines: Grant[]): Grant[] => lines.map(({ action, kind, resources }) => ({ action, kind, resources }));
export const refusedBy = (grants: Grant[], pairs: Pair[]) => pairs.filter(([a, r]) => !allowed(grants, a, r));

export function analyseKey(key: string, rows: UsageRow[], universe: Universe, window: Window = WINDOW): KeyAnalysis {
  const early = rows.filter((r) => r.hour < window.split), late = rows.filter((r) => r.hour >= window.split);
  const p = propose(early, universe, { start: window.start, end: window.split });
  const grants = grantsOf(p.lines);
  const whole = tally(rows, window.start);

  const later: KeyAnalysis["later"] = { calls: 0, refused: 0, pairs: [], examples: [] };
  const missed = new Map<string, Pair>();
  for (const r of late) {
    later.calls += r.calls;
    const no = refusedBy(grants, r.shape.pairs);
    if (!no.length) continue;
    later.refused += r.calls;
    no.forEach((x) => missed.set(id(x), x));
    if (later.examples.length < 5) later.examples.push({ at: r.hour, operation: r.shape.operation, document: r.shape.document, pairs: no });
  }
  later.pairs = [...missed.values()];

  const offered = (x: Pair) => p.offers.some((o) => covers(o.grant, ...x));
  const questions: Question[] = [];
  const ask = (pairs: Pair[], isMissed: boolean) => {
    const groups = new Map<string, Pair[]>();
    for (const x of pairs) if (!offered(x)) {
      const s = whole.get(id(x))!, c = sureOf(s.days, s.calls, window);
      if (!isMissed && c.level === "sure") continue;
      const why = c.level === "sure" ? `New since the proposal was made. ${c.why}` : c.level === "once" ? "Seen too rarely in 90 days: only once. Ask the owner." : `${c.why} Ask the owner.`;
      groups.set(`${x[0]}|${why}`, [...(groups.get(`${x[0]}|${why}`) ?? []), x]);
    }
    for (const [k, list] of groups) questions.push({ id: id(list[0]!), why: k.slice(k.indexOf("|") + 1), pairs: list, missed: isMissed });
  };
  ask(later.pairs, true);
  ask(p.lines.filter((l) => l.kind === "one" || l.kind === "list").flatMap((l) => l.resources.map((r): Pair => [l.action, r])), false);

  // A new version of the same program is not a second program.
  const program = (r: UsageRow) => r.agent.split("/")[0]!;
  const agents = [...new Set(rows.map(program))].map((name): AgentUse => {
    const mine = rows.filter((r) => program(r) === name), pairs = mine.flatMap((r) => r.shape.pairs);
    return { name, calls: mine.reduce((n, r) => n + r.calls, 0), actions: [...new Set(pairs.map((x) => x[0]))].sort(), pairs: new Set(pairs.map(id)).size };
  });
  const split = agents.length > 1 && agents.every((a, i) => agents.every((b, j) => i === j || !a.actions.some((x) => b.actions.includes(x))));

  const couldDo = sizeOf(universe);
  const usedToday = [...whole.values()].filter(({ pair: [a, r] }) => universe[a]?.includes(r)).map((s) => id(s.pair));
  const keeps = Object.entries(universe).reduce((n, [a, rs]) => n + rs.filter((r) => allowed(grants, a, r)).length, 0);
  const advice: Advice = !rows.length ? "revoke" : split ? "split" : questions.length || p.offers.length ? "ask" : "narrow";
  const calls = rows.reduce((n, r) => n + r.calls, 0);
  const out = {
    key, couldDo, did: whole.size, didToday: usedToday.length, usedToday, calls, lastUsed: rows.length ? Math.max(...rows.map((r) => r.hour)) : null,
    agents, proposal: p.lines, offers: p.offers, search: p.search, tried: p.tried, goesAway: couldDo - keeps, later, questions, advice, know: "",
  };
  out.know = sentence(out);
  return out;
}

function sentence(a: Omit<KeyAnalysis, "know">): string {
  if (a.advice === "revoke") return "Never used in 90 days. Revoke it, do not narrow it.";
  if (a.advice === "split") return `Two programs use it: ${a.agents.map((x) => x.name).join(" and ")}. Split it first.`;
  const offer = a.offers[0];
  if (offer) return `A new name each time (${offer.grant.resources[0]}…): a list is out of date the next day.`;
  if (a.questions[0]) return a.questions[0].why;
  const wide = a.proposal.find((l) => l.kind === "all");
  if (wide) return `Uses every resource for ${wide.action}, and new ones when they appear.`;
  return `Does the same ${a.did} ${a.did === 1 ? "thing" : "things"} again and again. Ready to watch.`;
}

export interface Answers { keep: string[]; leave: string[]; prefixes: string[]; added: Pair[] }
export const noAnswers = (): Answers => ({ keep: [], leave: [], prefixes: [], added: [] });

/** The proposal after a person has answered: what will really be granted. */
export function decided(a: Pick<KeyAnalysis, "proposal" | "questions" | "offers">, answers: Answers): Grant[] {
  let grants = grantsOf(a.proposal);
  for (const q of a.questions) {
    if (q.missed && answers.keep.includes(q.id)) for (const p of q.pairs) grants = addPair(grants, p);
    if (!q.missed && answers.leave.includes(q.id)) {
      const gone = new Set(q.pairs.map(id));
      grants = grants.map((g) => (g.kind === "one" || g.kind === "list" ? { ...g, resources: g.resources.filter((r) => !gone.has(`${g.action} ${r}`)) } : g))
        .filter((g) => g.resources.length > 0);
    }
  }
  for (const o of a.offers) if (answers.prefixes.includes(o.grant.resources[0]!)) grants = widen(grants, o.grant);
  for (const p of answers.added) grants = addPair(grants, p);
  return grants;
}
export const openQuestions = (a: Pick<KeyAnalysis, "questions">, answers: Answers) =>
  a.questions.filter((q) => !answers.keep.includes(q.id) && !answers.leave.includes(q.id));
