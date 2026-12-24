import { type Bar, type Change, DAYS, type Move, PAIR_MINUTES, type Person, type Plan, REWORK_MINUTES } from "./model";

export interface Block {
  person: string; day: number; minutes: number;
  kind: "review" | "second" | "rework" | "repair" | "pair";
  /** change, repair or area, by kind */
  ref: string;
}
export interface ChangeResult {
  id: string; reviewer: string | null; started: number | null; reviewed: number | null; lands: number | null;
  /** nobody on the team may ever approve it */
  blocked: boolean;
  /** the manager stopped it, or put its promise on hold */
  held: boolean;
}
export interface PromiseResult { id: string; open: number; lands: number | null; kept: boolean; late: number; held: boolean; /** part of it has no approver */ stuck: boolean }
export interface Result {
  blocks: Block[]; changes: Map<string, ChangeResult>; promises: PromiseResult[]; repaired: Map<string, number | null>;
}

export const effort = (c: Pick<Change, "lines" | "risk">, bar: Bar): number =>
  Math.max(10, Math.ceil((c.lines / bar[c.risk]) * 12) * 5);

type Phase = "first" | "fix" | "second" | "fix-first" | "only" | "done";
interface Job {
  c: Change; phase: Phase; left: number; from: number; reviewer: string | null; out: ChangeResult; reads: number;
}

export function readingOrder(plan: Plan, byPromise: boolean): Change[] {
  const promise = new Map(plan.promises.map((p) => [p.id, p]));
  const at = new Map(plan.changes.map((c, i) => [c.id, i]));
  const key = (c: Change): number[] => {
    const p = c.promise ? promise.get(c.promise) : undefined;
    const age = c.ready - c.waited;
    return byPromise ? [p ? p.due : 99, p?.must ? 0 : 1, age] : [age];
  };
  return [...plan.changes].sort((a, b) => {
    const x = key(a), y = key(b);
    for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i];
    return at.get(a.id)! - at.get(b.id)!;
  });
}

/**
 * Walks ten working days. Each morning a person's minutes go first to test repairs and pairing they
 * agreed to, then to the review queue in order. Work that changes hands continues the next day.
 */
export function simulate(plan: Plan, moves: Move[] = []): Result {
  const held = new Set<string>(), stopped = new Set<string>(), back = new Set<string>();
  const holder = new Map(plan.repairs.map((r) => [r.id, r.holder]));
  const pairs: { area: string; learner: string; owner: string; left: number; done: number | null }[] = [];
  let byPromise = false;
  for (const m of moves) {
    if (m.kind === "order") byPromise = true;
    else if (m.kind === "back") back.add(m.change);
    else if (m.kind === "stop") stopped.add(m.change);
    else if (m.kind === "hold") held.add(m.promise);
    else if (m.kind === "hand") holder.set(m.repair, m.to);
    else pairs.push({ ...m, left: PAIR_MINUTES, done: null });
  }

  const blocks: Block[] = [];
  const people = new Map(plan.people.map((p) => [p.id, p]));
  const repairs = plan.repairs.map((r) => ({ r, left: r.minutes, done: null as number | null }));
  const results = new Map<string, ChangeResult>();
  const jobs: Job[] = readingOrder(plan, byPromise).map((c) => {
    const isHeld = stopped.has(c.id) || (c.promise !== null && held.has(c.promise));
    const blocked = !plan.people.some((p) => p.id !== c.author && p.owns.includes(c.area))
      && (c.risk === "high" || !pairs.some((p) => p.area === c.area && p.learner !== c.author));
    const out: ChangeResult = { id: c.id, reviewer: null, started: null, reviewed: null, lands: null, blocked, held: isHeld };
    results.set(c.id, out);
    const reads = effort(c, plan.bar), fix = c.missing.length * REWORK_MINUTES;
    const phase: Phase = isHeld || blocked ? "done" : !fix ? "only" : back.has(c.id) ? "fix-first" : "first";
    return { c, phase, left: phase === "fix-first" ? fix : reads, from: c.ready, reviewer: null, out, reads };
  });

  const perDay = (p: Person, d: number) => (p.away.includes(d) ? 0 : p.minutes);
  for (let day = 0; day < DAYS; day++) {
    const free = new Map(plan.people.map((p) => [p.id, perDay(p, day)]));
    const spend = (id: string, want: number, kind: Block["kind"], ref: string): number => {
      const minutes = Math.min(want, free.get(id) ?? 0);
      if (minutes > 0) {
        free.set(id, free.get(id)! - minutes);
        blocks.push({ person: id, day, kind, ref, minutes });
      }
      return minutes;
    };

    for (const x of repairs) {
      if (x.done !== null) continue;
      x.left -= spend(holder.get(x.r.id)!, x.left, "repair", x.r.id);
      if (x.left <= 0) x.done = day;
    }
    for (const p of pairs) {
      if (p.done !== null) continue;
      const together = Math.min(p.left, free.get(p.learner) ?? 0, free.get(p.owner) ?? 0);
      spend(p.learner, together, "pair", p.area);
      spend(p.owner, together, "pair", p.area);
      p.left -= together;
      if (p.left <= 0) p.done = day;
    }

    const finishDay = (p: Person, minutes: number): number => {
      let left = minutes - free.get(p.id)!;
      for (let d = day + 1; d < DAYS && left > 0; d++) {
        left -= perDay(p, d);
        if (left <= 0) return d;
      }
      return left <= 0 ? day : DAYS;
    };
    const pick = (job: Job): string | null => {
      let best: Person | null = null, bestDay = DAYS + 1;
      for (const p of plan.people) {
        if (p.id === job.c.author) continue;
        const may = p.owns.includes(job.c.area) || (job.c.risk !== "high"
          && pairs.some((x) => x.area === job.c.area && x.learner === p.id && x.done !== null && x.done < day));
        if (!may) continue;
        const f = finishDay(p, job.left);
        if (f < bestDay || (f === bestDay && free.get(p.id)! > free.get(best!.id)!)) { best = p; bestDay = f; }
      }
      return best && free.get(best.id)! > 0 ? best.id : null;
    };

    for (const job of jobs) {
      if (job.phase === "done" || job.from > day) continue;
      const fixing = job.phase === "fix" || job.phase === "fix-first";
      if (!fixing && !job.reviewer) job.reviewer = pick(job);
      const who = fixing ? job.c.author : job.reviewer;
      if (!who || !people.has(who)) continue;
      const did = spend(who, job.left, fixing ? "rework" : job.phase === "second" ? "second" : "review", job.c.id);
      job.left -= did;
      if (!fixing && did > 0 && job.out.started === null) { job.out.started = day; job.out.reviewer = who; }
      if (job.left > 0) continue;
      job.from = day + 1;
      if (job.phase === "first") { job.phase = "fix"; job.left = job.c.missing.length * REWORK_MINUTES; }
      else if (job.phase === "fix") { job.phase = "second"; job.left = Math.ceil(job.reads / 10) * 5; }
      else if (job.phase === "fix-first") { job.phase = "only"; job.left = job.reads; }
      else { job.phase = "done"; job.out.reviewed = day; }
    }
  }

  // A failing test holds every merge in its area, however long ago the review was done.
  const repaired = new Map(repairs.map((x) => [x.r.id, x.done]));
  for (const { c, out } of jobs) {
    if (out.reviewed === null) continue;
    let lands: number | null = out.reviewed;
    for (const x of repairs) {
      if (x.r.area !== c.area) continue;
      lands = x.done === null || lands === null ? null : Math.max(lands, x.done);
    }
    out.lands = lands;
  }

  const promises = plan.promises.map((p): PromiseResult => {
    const mine = plan.changes.filter((c) => c.promise === p.id && !stopped.has(c.id)).map((c) => results.get(c.id)!);
    if (held.has(p.id)) return { id: p.id, open: mine.length, lands: null, kept: false, late: DAYS - p.due + 3, held: true, stuck: false };
    const lands = mine.reduce<number | null>((m, c) => (m === null || c.lands === null ? null : Math.max(m, c.lands)), 0);
    const late = lands === null ? DAYS - p.due + 1 : Math.max(0, lands - p.due);
    return { id: p.id, open: mine.length, lands, kept: late === 0, late, held: false, stuck: mine.some((c) => c.blocked) };
  });
  return { blocks, changes: results, promises, repaired };
}
