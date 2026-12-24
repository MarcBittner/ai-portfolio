import { DESK_NAME, problem, run, RULES, sameMove, type Outcome } from "./plan";
import { DESKS, MOST_MOVED, type Move, type Quarter } from "./types";

export type Reason = { move: Move; lost: string[]; later: string[]; helpedLess: number };
export type Kind = Move["kind"];
export type Advice = {
  moves: Move[];
  result: Outcome;
  reasons: Reason[];
  checked: number;
  /** True when every allowed combination was tried. */
  exact: boolean;
  only: Record<Kind, Outcome & { moves: Move[] }>;
  mustMissed: string[];
};

const EXACT_LIMIT = 15000;
const BEAM = 12;

export function candidates(q: Quarter): Move[] {
  const all: Move[] = [];
  for (const l of q.launches) for (const kind of ["stop", "narrow", "first"] as const) all.push({ kind, launch: l.id });
  for (const t of q.teams) all.push({ kind: "agents", team: t.id });
  for (const from of q.teams) for (const to of q.teams) for (let count = 1; count <= MOST_MOVED; count++) all.push({ kind: "people", from: from.id, to: to.id, count });
  return all.filter((m) => !problem(q, [], m));
}

type Plan = { moves: Move[]; out: Outcome; score: number[] };

/** Smaller is better, compared left to right. */
function score(q: Quarter, moves: Move[], out: Outcome, keep: Move[]): number[] {
  const missed = q.launches.filter((l, i) => l.must && !out.rows[i].inQuarter).length;
  const stopped = out.rows.reduce((s, r) => s + (r.stopped ? r.worth : 0), 0);
  const people = moves.reduce((s, m) => s + (m.kind === "people" ? m.count : 0), 0);
  const weeks = out.rows.reduce((s, r) => s + (r.stopped ? 0 : (r.finish ?? RULES.horizon)), 0);
  const dropped = keep.filter((k) => !moves.some((m) => sameMove(m, k))).length;
  return [missed, -out.helped, dropped, stopped, moves.length, people, weeks];
}

function better(a: number[], b: number[]): boolean {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
  return false;
}

function choose(n: number, k: number): number {
  let r = 1;
  for (let i = 0; i < k; i++) r = (r * (n - i)) / (i + 1);
  return r;
}

function search(q: Quarter, pool: Move[], keep: Move[]) {
  let best: Plan | null = null;
  let checked = 0;
  const visit = (moves: Move[]): Plan => {
    const out = run(q, moves);
    const plan = { moves, out, score: score(q, moves, out, keep) };
    checked++;
    if (!best || better(plan.score, best.score)) best = plan;
    return plan;
  };
  let size = 0;
  for (let k = 0; k <= q.maxMoves; k++) size += choose(pool.length, k);
  const exact = size <= EXACT_LIMIT;
  if (exact) {
    const grow = (moves: Move[], from: number) => {
      visit(moves);
      if (moves.length === q.maxMoves) return;
      for (let i = from; i < pool.length; i++) if (!problem(q, moves, pool[i])) grow([...moves, pool[i]], i + 1);
    };
    grow([], 0);
  } else {
    let front = [visit([])];
    for (let k = 1; k <= q.maxMoves; k++) {
      const next: Plan[] = [];
      const seen = new Set<string>();
      for (const p of front) {
        for (const m of pool) {
          if (problem(q, p.moves, m)) continue;
          const moves = [...p.moves, m];
          const key = moves.map((x) => JSON.stringify(x)).sort().join();
          if (seen.has(key)) continue;
          seen.add(key);
          next.push(visit(moves));
        }
      }
      front = next.sort((a, b) => (better(a.score, b.score) ? -1 : better(b.score, a.score) ? 1 : 0)).slice(0, BEAM);
    }
  }
  return { ...(best as unknown as Plan), checked, exact };
}

export function reasonsFor(q: Quarter, moves: Move[], result = run(q, moves)): Reason[] {
  return moves.map((move) => {
    const without = run(q, moves.filter((m) => m !== move));
    const lost: string[] = [];
    const later: string[] = [];
    result.rows.forEach((r, i) => {
      const w = without.rows[i];
      if (r.inQuarter && !w.inQuarter) lost.push(r.id);
      else if (r.finish !== null && (w.finish === null || w.finish > r.finish)) later.push(r.id);
    });
    return { move, lost, later, helpedLess: result.helped - without.helped };
  });
}

export function advise(q: Quarter, keep: Move[] = []): Advice {
  const pool = candidates(q);
  const best = search(q, pool, keep);
  const only = Object.fromEntries(
    (["people", "agents", "stop", "narrow", "first"] as Kind[]).map((k) => {
      const b = search(q, pool.filter((m) => m.kind === k), []);
      return [k, { ...b.out, moves: b.moves }];
    }),
  ) as Advice["only"];
  // Decisions already taken come first, in the order they were taken.
  const place = (m: Move) => { const i = keep.findIndex((k) => sameMove(k, m)); return i < 0 ? keep.length : i; };
  const moves = [...best.moves].sort((a, b) => place(a) - place(b));
  const result = run(q, moves);
  return {
    moves, result, reasons: reasonsFor(q, moves, result), checked: best.checked, exact: best.exact, only,
    mustMissed: q.launches.filter((l, i) => l.must && !result.rows[i].inQuarter).map((l) => l.id),
  };
}

/** The largest build overrun, in steps of 5%, at which the plan still ships the same launches. */
export function holdsUntil(q: Quarter, moves: Move[]): number {
  const ships = (overrun: number) => run({ ...q, overrun }, moves).rows.filter((r) => r.inQuarter).map((r) => r.id);
  const base = ships(q.overrun);
  let ok = q.overrun;
  for (let o = q.overrun + 5; o <= 100; o += 5) {
    const now = ships(o);
    if (!base.every((id) => now.includes(id))) break;
    ok = o;
  }
  return ok;
}

export type Lever = { label: string; finish: number | null; refused: string };

/** What each single change would do to one launch, by running the quarter again with it. */
export function levers(quarter: Quarter, moves: Move[], id: string): Lever[] {
  // A lever is a question about one launch, so it is answered even when the quarter can take no further change.
  const q = { ...quarter, maxMoves: moves.length + 1 };
  const l = q.launches.find((x) => x.id === id)!;
  const week = (q2: Quarter, m = moves) => run(q2, m).rows.find((r) => r.id === id)!.finish;
  const out: Lever[] = [{
    label: `One more engineer in ${l.team}, from today`, refused: "",
    finish: week({ ...q, teams: q.teams.map((t) => (t.id === l.team ? { ...t, engineers: t.engineers + 1 } : t)) }),
  }];
  const tryMove = (label: string, m: Move) => {
    if (moves.some((x) => sameMove(x, m))) return;
    const refused = problem(q, moves, m);
    out.push({ label, refused, finish: refused ? null : week(q, [...moves, m]) });
  };
  tryMove(`Agents write ordinary code in ${l.team}`, { kind: "agents", team: l.team });
  for (const d of DESKS) {
    out.push({ label: `8 more ${DESK_NAME[d]} hours a week`, refused: "", finish: week({ ...q, hours: { ...q.hours, [d]: q.hours[d] + 8 } }) });
  }
  tryMove("First in every line", { kind: "first", launch: id });
  if (run(q, moves).rows.find((r) => r.id === id)!.medical) tryMove("Narrower wording", { kind: "narrow", launch: id });
  return out;
}
