import { STEPS, STEP_NAME, type Blade, type Dataset, type Inspection, type Settings, type Step } from "./types";

/** The usual aerospace bar: 90% detection shown with 95% confidence. */
export const REQUIRED_POD = 0.9;

export type Status = "defect" | "hold" | "notify" | "free" | "closed";

export interface StationState {
  station: string;
  hits: number;
  trials: number;
  misses: string[];
  bound: number;
  qualified: boolean;
  inService: boolean;
  voided: number;
}

export interface Cause {
  key: string;
  step: Step;
  value: string;
  defects: string[];
  clean: number;
  total: number;
  /** Chance that a bad batch would still look this clean. */
  chance: number;
  cleared: boolean;
  byHand: boolean;
  /** Clean blades still needed at the re-inspection station, null when no number would do it. */
  needed: number | null;
  /** Furnace only: the runs that stay under suspicion. */
  runs: number[];
}

export interface BladeState extends Blade {
  status: Status;
  suspectOf: { step: Step; value: string }[];
  why: string;
}

export interface Analysis {
  blades: BladeState[];
  causes: Cause[];
  stations: StationState[];
}

export function lowerBound(hits: number, trials: number): number {
  if (hits <= 0) return 0;
  // P(at least `hits` of `trials` | p) rises with p, so bisect for the p that gives 5%.
  const tail = (p: number) => {
    let term = trials * Math.log(p);
    let sum = Math.exp(term);
    for (let miss = 1; miss <= trials - hits; miss++) {
      term += Math.log((trials - miss + 1) / miss) + Math.log1p(-p) - Math.log(p);
      sum += Math.exp(term);
    }
    return sum;
  };
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (tail(mid) < 0.05) lo = mid;
    else hi = mid;
  }
  return lo;
}

export const stepIndex = (s: Step) => STEPS.indexOf(s);
export const LAST_STEP: Step = STEPS[STEPS.length - 1];

export function listedSteps(ds: Dataset, mode: string): Step[] {
  return STEPS.filter((s) => ds.causes.some((c) => c.mode === mode && c.step === s));
}

function checksByStation(ds: Dataset) {
  const out = new Map<string, Dataset["checks"]>();
  for (const c of ds.checks) out.set(c.station, [...(out.get(c.station) ?? []), c]);
  for (const list of out.values()) list.sort((a, b) => a.at.localeCompare(b.at));
  return out;
}

/** An accept stands when the check before it passed and the next one did not fail. */
function inControl(checks: Dataset["checks"] | undefined, at: string): boolean {
  if (!checks) return false;
  let before: string | null = null;
  for (const c of checks) {
    if (c.at < at || (c.at === at && c.result === "pass")) before = c.result;
    else return before === "pass" && c.result === "pass";
  }
  return before === "pass";
}

/** Why an accept does not count for this defect, or an empty string when it does. */
export function acceptProblem(ds: Dataset, mode: string, i: Inspection): string {
  if (!ds.capability.some((c) => c.station === i.station && c.mode === mode)) return "has not been shown to see this defect";
  if (!inControl(checksByStation(ds).get(i.station), i.at)) return "void, no good check covers it";
  return "";
}

export interface Index {
  ds: Dataset;
  set: Settings;
  stations: StationState[];
  defect: Set<string>;
  /** Accepts made while the station was in control and able to see this defect. */
  accepts: Map<string, Inspection[]>;
  rejectedElse: Map<string, string>;
  bound: Map<string, StationState>;
  steps: Step[];
  /** Accepts assumed by the planner, made at the chosen station after the last step. */
  assumed: ReadonlySet<string>;
  /** Evidence on record per step and blade. The planner asks for it thousands of times. */
  known: Map<Step, Map<string, Evidence>>;
}

export interface Evidence {
  pod: number;
  by?: Inspection;
}

export function buildIndex(ds: Dataset, set: Settings): Index {
  const checks = checksByStation(ds);
  const steps = listedSteps(ds, set.mode);
  const lastStep = Math.max(-1, ...steps.map(stepIndex));
  const caps = new Map(ds.capability.filter((c) => c.mode === set.mode).map((c) => [c.station, c]));

  const defect = new Set(ds.blades.filter((b) => b.reported).map((b) => b.serial));
  const rejectedElse = new Map<string, string>();
  for (const i of ds.inspections) {
    if (i.result !== "reject") continue;
    if (caps.has(i.station)) defect.add(i.serial);
    else rejectedElse.set(i.serial, i.station);
  }

  const accepts = new Map<string, Inspection[]>();
  const misses = new Map<string, Set<string>>();
  const voided = new Map<string, number>();
  for (const i of ds.inspections) {
    if (i.result !== "accept" || !caps.has(i.station)) continue;
    if (!inControl(checks.get(i.station), i.at)) {
      voided.set(i.station, (voided.get(i.station) ?? 0) + 1);
      continue;
    }
    const list = accepts.get(i.serial);
    if (list) list.push(i);
    else accepts.set(i.serial, [i]);
    // Before the last possible cause the defect may not have existed yet, so that is no miss.
    if (defect.has(i.serial) && stepIndex(i.after) >= lastStep) {
      misses.set(i.station, (misses.get(i.station) ?? new Set()).add(i.serial));
    }
  }

  const stations = [...caps.values()].map((c): StationState => {
    const missed = [...(misses.get(c.station) ?? [])];
    const trials = c.trials + missed.length;
    const bound = lowerBound(c.hits, trials);
    return {
      station: c.station, hits: c.hits, trials, misses: missed, bound,
      qualified: bound >= REQUIRED_POD,
      inService: checks.get(c.station)?.at(-1)?.result === "pass",
      voided: voided.get(c.station) ?? 0,
    };
  });
  return {
    ds, set, stations, defect, accepts, rejectedElse, steps,
    bound: new Map(stations.map((s) => [s.station, s])), assumed: new Set(), known: new Map(),
  };
}

function onRecord(ix: Index, serial: string, step: Step): Evidence {
  let best: Evidence = { pod: 0 };
  if (ix.defect.has(serial)) return best;
  for (const i of ix.accepts.get(serial) ?? []) {
    const st = ix.bound.get(i.station)!;
    if (st.qualified && st.bound > best.pod && stepIndex(i.after) >= stepIndex(step)) best = { pod: st.bound, by: i };
  }
  return best;
}

/** Best proven detection among accepts that count for this step, 0 when there is none. */
export function evidence(ix: Index, serial: string, step: Step): Evidence {
  let known = ix.known.get(step);
  if (!known) ix.known.set(step, (known = new Map()));
  let best = known.get(serial);
  if (!best) known.set(serial, (best = onRecord(ix, serial, step)));
  if (ix.assumed.has(serial) && !ix.defect.has(serial)) {
    const st = ix.bound.get(ix.set.station);
    if (st?.qualified && st.bound > best.pod) best = { pod: st.bound };
  }
  return best;
}

export const limit = (set: Settings) => set.wrongCallPct / 100;

/** Chance that every inspected blade here looks clean although the batch is bad. */
function looksClean(ix: Index, blades: Blade[], step: Step): { chance: number; clean: number } {
  let chance = 1;
  let clean = 0;
  for (const b of blades) {
    const { pod } = evidence(ix, b.serial, step);
    if (pod > 0) {
      chance *= 1 - pod / ix.set.oneIn;
      clean++;
    }
  }
  return { chance, clean };
}

function moreNeeded(ix: Index, chance: number): number | null {
  const st = ix.bound.get(ix.set.station);
  if (!st?.qualified) return null;
  let n = 0;
  for (let c = chance; c > limit(ix.set); c *= 1 - st.bound / ix.set.oneIn) n++;
  return n;
}

export interface FurnaceWalk {
  runs: number[];
  chance: number;
  clean: number;
}

/**
 * How long can the furnace have been drifting around a bad run? A start (or end) of the drift is excluded
 * once all clean blades between it and the bad run would be too lucky.
 */
export function furnaceWindow(ix: Index, blades: Blade[]): FurnaceWalk {
  const byRun = new Map<number, Blade[]>();
  for (const b of blades) {
    const inRun = byRun.get(b.run);
    if (inRun) inRun.push(b);
    else byRun.set(b.run, [b]);
  }
  const runs = [...byRun.keys()].sort((a, b) => a - b);
  const facts = new Map(runs.map((r) => {
    const inRun = byRun.get(r)!;
    return [r, { ...looksClean(ix, inRun, "furnace"), defects: inRun.filter((b) => ix.defect.has(b.serial)).length }];
  }));
  const suspect = new Set<number>();
  let chance = 0;
  let clean = 0;
  for (const bad of runs.filter((r) => facts.get(r)!.defects > 0)) {
    const own = facts.get(bad)!;
    const start = own.defects === 1 ? own.chance : 1;
    if (start >= chance) {
      chance = start;
      clean = own.clean;
    }
    if (start <= limit(ix.set)) continue;
    suspect.add(bad);
    for (const dir of [-1, 1]) {
      let acc = start;
      for (let i = runs.indexOf(bad) + dir; i >= 0 && i < runs.length; i += dir) {
        const f = facts.get(runs[i])!;
        if (f.defects > 0) acc = 1;
        else acc *= f.chance;
        if (acc <= limit(ix.set)) break;
        suspect.add(runs[i]);
      }
    }
  }
  return { runs: [...suspect].sort((a, b) => a - b), chance, clean };
}

/** One defect may be a stray. A second one in the same batch keeps the batch open. */
export function batchCleared(ix: Index, members: Blade[], step: Step): boolean {
  return members.filter((b) => ix.defect.has(b.serial)).length === 1 && looksClean(ix, members, step).chance <= limit(ix.set);
}

export function membersOf(ix: Index, step: Step, value: string): Blade[] {
  return ix.ds.blades.filter((b) => b[step] === value);
}

export function findCauses(ix: Index): Cause[] {
  const out: Cause[] = [];
  const bad = ix.ds.blades.filter((b) => ix.defect.has(b.serial));
  for (const step of ix.steps) {
    for (const value of [...new Set(bad.map((b) => b[step]))].sort()) {
      const members = membersOf(ix, step, value);
      const defects = members.filter((b) => ix.defect.has(b.serial)).map((b) => b.serial);
      const base = { key: `${step}:${value}`, step, value, defects, byHand: ix.set.removed.includes(step) };
      if (step === "furnace") {
        const w = furnaceWindow(ix, members);
        const perRun = new Map<number, number>();
        for (const b of members) if (ix.defect.has(b.serial)) perRun.set(b.run, (perRun.get(b.run) ?? 0) + 1);
        out.push({
          ...base, clean: w.clean, total: members.filter((b) => w.runs.includes(b.run)).length, chance: w.chance,
          cleared: w.runs.length === 0, runs: w.runs,
          needed: [...perRun.values()].some((n) => n > 1) ? null : moreNeeded(ix, w.chance),
        });
      } else {
        const { chance, clean } = looksClean(ix, members, step);
        out.push({
          ...base, clean, total: members.length, chance, runs: [],
          cleared: batchCleared(ix, members, step),
          needed: defects.length === 1 ? moreNeeded(ix, chance) : null,
        });
      }
    }
  }
  return out;
}

const reasonText = (step: Step, value: string) =>
  step === "furnace" ? `furnace ${value} drift window` : `${STEP_NAME[step]} ${value}`;

export function judge(ix: Index): Analysis {
  const causes = findCauses(ix);
  const open = causes.filter((c) => !c.cleared && !c.byHand);
  const blades = ix.ds.blades.map((b): BladeState => {
    const suspectOf = open
      .filter((c) => b[c.step] === c.value && (c.step !== "furnace" || c.runs.includes(b.run)))
      .map(({ step, value }) => ({ step, value }));
    const shipped = b.location === "shipped";
    const say = (status: Status, why: string): BladeState => ({ ...b, status, suspectOf, why });
    if (ix.defect.has(b.serial)) return say("defect", b.reported ? "Reported with the defect." : "Rejected with the defect.");
    const other = ix.rejectedElse.get(b.serial);
    if (other) return say(shipped ? "notify" : "hold", `Rejected at ${other} for something else.`);

    if (suspectOf.length > 0) {
      const reasons = suspectOf.map((s) => reasonText(s.step, s.value)).join(", ");
      const last = suspectOf.reduce((a, s) => (stepIndex(s.step) > stepIndex(a) ? s.step : a), suspectOf[0].step);
      const own = evidence(ix, b.serial, last);
      if (own.pod > 0) {
        return say(shipped ? "closed" : "free",
          `Shares ${reasons}, but passed ${own.by?.station ?? ix.set.station}, which has proven it can see this defect.`);
      }
      return say(shipped ? "notify" : "hold", `Shares ${reasons}, and no inspection that counts has cleared it.`);
    }
    if (!ix.accepts.has(b.serial) && !ix.assumed.has(b.serial)) {
      return say(shipped ? "notify" : "hold", "Outside every open cause, but it has no valid inspection for this defect.");
    }
    return say(shipped ? "closed" : "free", "Outside every open cause, with a valid inspection on file.");
  });
  return { blades, causes, stations: ix.stations };
}

export const analyze = (ds: Dataset, set: Settings): Analysis => judge(buildIndex(ds, set));

export const count = (a: Analysis, s: Status) => a.blades.filter((b) => b.status === s).length;

/** What a hold on the reported blade's alloy heat alone would have got wrong. */
export function heatHold(a: Analysis) {
  const heats = new Set(a.blades.filter((b) => b.status === "defect").map((b) => b.heat));
  const missed = a.blades.filter((b) => (b.status === "hold" || b.status === "notify") && !heats.has(b.heat));
  return {
    heats: [...heats],
    missed: missed.length,
    stoppedForNothing: a.blades.filter((b) => b.status === "free" && heats.has(b.heat)).length,
  };
}
