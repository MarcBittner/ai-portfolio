import { closesAt, deactivatedAt } from "./model";
import type { Finishes, Loss, Plan, Run, Step, Way } from "./types";

/** Ways without member records may stay open this long before they need a step of their own. */
const NO_RECORDS_LIMIT = 1440;

type Slot = "prep" | "first" | "after";
type Slots = Record<string, Slot>;
interface Job { id: string; wayId: string; type: "cut" | "handover"; minutes: number; rank: number; handoverFirst: boolean }

export const newRun = (plan?: Plan): Run => ({
  now: 0, done: {}, handed: plan ? plan.prep.map((s) => s.wayId) : [], retryAt: {}, forced: [], late: [], trail: [],
});

const itHandover = (w: Way) => (w.handover?.by === "it" ? w.handover.minutes : 0);

/** Which ways need a step by hand, and how many members each step protects. */
function cutsNeeded(ways: Way[], target: number, run: Run, identityAt: number, skip: Set<string>): Map<string, number> {
  const id = ways.find((w) => w.kind === "identity");
  const auto: Finishes = { ...run.done };
  if (id && !(id.id in run.done)) auto[id.id] = identityAt;
  const limit = (w: Way) => Math.max(w.records > 0 ? target : NO_RECORDS_LIMIT, run.now + (w.handsOn ?? 0));
  const needed = new Map<string, number>();
  for (const w of ways) {
    if (w.kind === "identity" || w.closesWith || w.id in run.done || w.handsOn === null || skip.has(w.id)) continue;
    if (w.kind === "device" || closesAt(w, ways, auto, run.forced) > limit(w)) needed.set(w.id, w.records);
  }
  for (const w of ways) {
    const parent = ways.find((p) => p.id === w.closesWith);
    if (!parent || w.id in run.done) continue;
    if (!run.forced.includes(w.id)) {
      if (needed.has(parent.id)) { needed.set(parent.id, needed.get(parent.id)! + w.records); continue; }
      if (deactivatedAt(parent, ways, auto, run.forced) <= limit(w)) continue;
      if (parent.handsOn !== null && !(parent.id in run.done)) { needed.set(parent.id, parent.records + w.records); continue; }
    }
    if (w.handsOn !== null) needed.set(w.id, w.records);
  }
  if (id && !(id.id in run.done)) needed.set(id.id, Infinity);
  return needed;
}

function jobsFor(ways: Way[], needed: Map<string, number>, slots: Slots): Job[] {
  const cuts = ways.filter((w) => needed.has(w.id)).map((w): Job => {
    const first = slots[w.id] === "first";
    const minutes = w.handsOn! + (first ? itHandover(w) : 0);
    // Weighted shortest processing time: with one worker this order gives the least total members x time.
    return { id: w.id, wayId: w.id, type: "cut", minutes, rank: needed.get(w.id)! / minutes, handoverFirst: first };
  });
  const later = ways.filter((w) => slots[w.id] === "after" || (slots[w.id] === "first" && !needed.has(w.id)))
    .map((w): Job => ({ id: `h:${w.id}`, wayId: w.id, type: "handover", minutes: itHandover(w), rank: 1e-6 / itHandover(w), handoverFirst: false }));
  return [...cuts, ...later].sort((a, b) => (a.rank === b.rank ? 0 : b.rank - a.rank));
}

function schedule(jobs: Job[], run: Run): Step[] {
  const left = [...jobs];
  const steps: Step[] = [];
  let t = run.now;
  while (left.length) {
    let i = left.findIndex((j) => (run.retryAt[j.id] ?? 0) <= t);
    if (i < 0) {
      t = Math.min(...left.map((j) => run.retryAt[j.id]));
      i = left.findIndex((j) => run.retryAt[j.id] <= t);
    }
    const [j] = left.splice(i, 1);
    steps.push({ id: j.id, wayId: j.wayId, type: j.type, start: t, finish: (t += j.minutes), handoverFirst: j.handoverFirst });
  }
  return steps;
}

function prepSteps(ways: Way[], slots: Slots, notice: number): Step[] {
  const it = ways.filter((w) => slots[w.id] === "prep");
  let t = -it.reduce((s, w) => s + itHandover(w), 0);
  const step = (w: Way, start: number, finish: number): Step =>
    ({ id: `p:${w.id}`, wayId: w.id, type: "prep", start, finish, handoverFirst: false });
  return [
    ...ways.filter((w) => w.handover?.by === "leaver" && w.handover.minutes <= notice).map((w) => step(w, -w.handover!.minutes, 0)),
    ...it.map((w) => step(w, t, (t += itHandover(w)))),
  ].sort((a, b) => a.start - b.start);
}

function build(ways: Way[], target: number, notice: number, run: Run, started: boolean, slots: Slots): Plan {
  const id = ways.find((w) => w.kind === "identity");
  const identityAt = id
    ? Math.max(run.now, run.retryAt[id.id] ?? 0) + id.handsOn! + (slots[id.id] === "first" ? itHandover(id) : 0)
    : Infinity;
  const skip = new Set<string>();
  let needed: Map<string, number>, steps: Step[], finishes: Finishes;
  for (;;) {
    needed = cutsNeeded(ways, target, run, identityAt, skip);
    steps = schedule(jobsFor(ways, needed, slots), run);
    finishes = { ...run.done };
    for (const s of steps) if (s.type === "cut") finishes[s.wayId] = s.finish;
    // A step that would come after the app has closed by itself is wasted work.
    const wasted = ways.filter((w) => {
      if (w.kind !== "app" || !needed.has(w.id) || ways.some((c) => c.closesWith === w.id)) return false;
      const { [w.id]: own, ...rest } = finishes;
      return closesAt(w, ways, rest, run.forced) <= own;
    });
    if (!wasted.length) break;
    wasted.forEach((w) => skip.add(w.id));
  }

  const prep = started ? [] : prepSteps(ways, slots, notice);
  const handed = new Set([...run.handed, ...prep.map((s) => s.wayId)]);
  const closing = new Map(ways.map((w) => [w.id, closesAt(w, ways, finishes, run.forced)]));
  const losses: Loss[] = [];
  for (const w of ways) {
    if (!w.handover || handed.has(w.id)) continue;
    const text = w.handover.ifMissed;
    if (w.handover.by === "leaver") losses.push({ wayId: w.id, text, from: null, to: null });
    const late = steps.find((s) => s.id === `h:${w.id}`);
    if (late && late.finish > closing.get(w.id)!) losses.push({ wayId: w.id, text, from: closing.get(w.id)!, to: late.finish });
  }

  const withRecords = ways.filter((w) => w.records > 0);
  const known = withRecords.filter((w) => closing.get(w.id)! < Infinity);
  const lastClose = Math.max(0, ...known.map((w) => closing.get(w.id)!));
  return {
    prep, steps, finishes, losses, lastClose,
    overrun: Math.max(0, lastClose - target),
    floors: withRecords.filter((w) => {
      if (w.kind === "device") return w.onlineIn !== null && w.onlineIn > target;
      return w.handsOn === null && id !== undefined && closesAt(w, ways, { [id.id]: id.handsOn! }) > target;
    }).map((w) => w.id),
    unknown: withRecords.filter((w) => closing.get(w.id) === Infinity).map((w) => w.id),
    helper: null,
    handsOnMinutes: [...steps, ...prep.filter((s) => ways.find((w) => w.id === s.wayId)!.handover!.by === "it")]
      .reduce((sum, s) => sum + s.finish - s.start, 0),
    recordHours: known.reduce((sum, w) => sum + w.records * closing.get(w.id)!, 0) / 60,
  };
}

/** The fewest steps a second person must take so that both finish inside the limit. */
function helperSteps(ways: Way[], target: number, run: Run, slots: Slots): string[] | null {
  const room = target - run.now;
  const id = ways.find((w) => w.kind === "identity");
  const identityAt = id ? run.now + id.handsOn! : Infinity;
  const needed = cutsNeeded(ways, target, run, identityAt, new Set());
  if ([...needed.keys()].some((k) => (run.retryAt[k] ?? 0) > run.now)) return null;
  const jobs = jobsFor(ways, needed, slots).filter((j) => j.type === "cut" && ways.find((w) => w.id === j.wayId)!.records > 0);
  const total = jobs.reduce((s, j) => s + j.minutes, 0)
    + (id && !(id.id in run.done) ? id.handsOn! + (slots[id.id] === "first" ? itHandover(id) : 0) : 0);
  if (jobs.length > 16) return null;
  let best: { n: number; minutes: number; ids: string[] } | null = null;
  for (let mask = 1; mask < 1 << jobs.length; mask++) {
    const mine = jobs.filter((_, i) => mask & (1 << i));
    const minutes = mine.reduce((s, j) => s + j.minutes, 0);
    if (minutes > room || total - minutes > room) continue;
    if (!best || mine.length < best.n || (mine.length === best.n && minutes < best.minutes)) {
      best = { n: mine.length, minutes, ids: mine.map((j) => j.wayId) };
    }
  }
  return best?.ids ?? null;
}

export function makePlan(ways: Way[], target: number, notice: number, run?: Run): Plan {
  const r = run ?? newRun();
  const open = ways.filter((w) => itHandover(w) > 0 && !r.handed.includes(w.id));
  let best: { plan: Plan; slots: Slots } | null = null;
  const better = (a: Plan, b: Plan) =>
    a.overrun - b.overrun || a.losses.length - b.losses.length || a.recordHours - b.recordHours || a.handsOnMinutes - b.handsOnMinutes;

  const walk = (i: number, slots: Slots, prepMinutes: number) => {
    if (i === open.length) {
      const plan = build(ways, target, notice, r, !!run, slots);
      if (!best || better(plan, best.plan) < 0) best = { plan, slots };
      return;
    }
    const w = open[i];
    if (!run && prepMinutes + itHandover(w) <= notice) walk(i + 1, { ...slots, [w.id]: "prep" }, prepMinutes + itHandover(w));
    if (!(w.id in r.done)) walk(i + 1, { ...slots, [w.id]: "first" }, prepMinutes);
    walk(i + 1, { ...slots, [w.id]: "after" }, prepMinutes);
  };
  walk(0, {}, 0);
  const { plan, slots } = best!;
  if (plan.overrun > 0) plan.helper = helperSteps(ways, target, r, slots);
  return plan;
}
