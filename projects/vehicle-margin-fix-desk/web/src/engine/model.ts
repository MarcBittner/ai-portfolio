export const G0 = 9.80665; // m/s2
// Splitting 1 kg of water into gas stores 285.83 kJ/mol over 18.015 g/mol; whatever goes in above that comes out as heat.
export const SPLIT_KWH_PER_KG = 285.83 / 18.015 / 3.6;

export type Basis = "weighed" | "drawn" | "guess";
export type Run = { run: string; thrust: number; flow: number; counted: boolean; note: string };
export type CellRun = { run: string; watts: number; water: number; counted: boolean; note: string };
export type MassItem = { item: string; kg: number; basis: Basis };
export type Fix = {
  fix: string; lead: string; team: string; build: number; stand: number;
  mass: number; isp: number; kwh: number; leak: number; power: number; radiator: number; water: number;
};
export type Test = { test: string; measures: "isp" | "kwh" | "dry"; runs: number; cal: number; days: number };
export type Rules = {
  shipDays: number; bar: number; closeout: number; delivery: number;
  dvNeed: number; gasDays: number; wetLimit: number;
  water: number; residual: number; mission: number;
  leak: number; leakSd: number; power: number; powerPct: number; radiator: number; radiatorPct: number;
  thrustCal: number; cellCal: number;
};
export type Vehicle = { runs: Run[]; cells: CellRun[]; masses: MassItem[]; fixes: Fix[]; tests: Test[]; rules: Rules };

export type Est = { mean: number; sd: number };
export type InputKey = "isp" | "dry" | "kwh" | "leak" | "power" | "radiator";
export type Inputs = Record<InputKey, Est>;
export type ReqKey = "dv" | "gas" | "heat" | "wet";
export type Req = { key: ReqKey; value: number; need: number; margin: number; sd: number; chance: number; ok: boolean };

// Expected growth and one-sigma spread, as a share of the present number.
export const GROWTH: Record<Basis, { add: number; sd: number }> = {
  weighed: { add: 0, sd: 0.005 }, drawn: { add: 0.04, sd: 0.02 }, guess: { add: 0.12, sd: 0.06 },
};

export function normalCdf(z: number): number {
  // Abramowitz and Stegun 26.2.17, error below 1e-7
  const t = 1 / (1 + 0.2316419 * Math.abs(z));
  const p = Math.exp((-z * z) / 2) / Math.sqrt(2 * Math.PI) *
    t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return z >= 0 ? 1 - p : p;
}

export const ispOf = (r: Run) => r.thrust / (r.flow / 1000) / G0;
export const kwhOf = (r: CellRun) => r.watts / r.water;

export function spread(xs: number[]): { mean: number; sd: number } {
  const mean = xs.reduce((a, b) => a + b, 0) / xs.length;
  return { mean, sd: Math.sqrt(xs.reduce((a, x) => a + (x - mean) ** 2, 0) / (xs.length - 1)) };
}

/** Repeating a run shrinks the scatter. It does nothing for a meter that reads wrong the same way each time. */
export function measured(xs: number[], calPct: number, extraRuns = 0): Est {
  const s = spread(xs);
  return { mean: s.mean, sd: Math.hypot(s.sd / Math.sqrt(xs.length + extraRuns), (calPct / 100) * s.mean) };
}

export function dryMass(items: MassItem[], allWeighed = false): Est {
  let mean = 0, varSum = 0;
  for (const i of items) {
    const g = GROWTH[i.basis];
    const kg = i.kg * (1 + g.add);
    mean += kg;
    varSum += (allWeighed ? kg * GROWTH.weighed.sd : i.kg * g.sd) ** 2;
  }
  return { mean, sd: Math.sqrt(varSum) };
}

const counted = <T extends { counted: boolean }>(rows: T[], all: boolean) => rows.filter((r) => all || r.counted);

export function inputs(v: Vehicle, everyRun = false): Inputs {
  const r = v.rules;
  return {
    isp: measured(counted(v.runs, everyRun).map(ispOf), r.thrustCal),
    kwh: measured(counted(v.cells, everyRun).map(kwhOf), r.cellCal),
    dry: dryMass(v.masses),
    leak: { mean: r.leak, sd: r.leakSd },
    power: { mean: r.power, sd: (r.power * r.powerPct) / 100 },
    radiator: { mean: r.radiator, sd: (r.radiator * r.radiatorPct) / 100 },
  };
}

type Point = Record<InputKey, number>;

/** Value and need of the four closing conditions at one point. `got[i]` is the share of fix i's promise that turns up. */
export function physics(p: Point, rules: Rules, fixes: Fix[], got: number[]): Record<ReqKey, { value: number; need: number }> {
  let { isp, dry, kwh, leak, power, radiator } = p;
  let water = rules.water;
  fixes.forEach((f, i) => {
    dry += f.mass;
    water += f.water;
    isp += f.isp * got[i]; kwh += f.kwh * got[i]; leak += f.leak * got[i];
    power += f.power * got[i]; radiator += f.radiator * got[i];
  });
  // Worst case for a leak: the water that will be lost is still on board and has to be pushed through every burn.
  const dead = rules.residual + (Math.max(leak, 0) * rules.mission) / 1000;
  const wet = dry + water;
  const end = Math.min(dry + dead, wet);
  return {
    dv: { value: isp * G0 * Math.log(wet / end), need: rules.dvNeed },
    gas: { value: (water * kwh * 1000) / (power * 24), need: rules.gasDays },
    heat: { value: power * Math.max(0, 1 - SPLIT_KWH_PER_KG / kwh), need: radiator },
    wet: { value: wet, need: rules.wetLimit },
  };
}

export const REQS: ReqKey[] = ["dv", "gas", "heat", "wet"];
const marginOf = (k: ReqKey, q: { value: number; need: number }) => (k === "dv" ? q.value - q.need : q.need - q.value);

export function check(v: Vehicle, chosen: Fix[], inp: Inputs = inputs(v)): Req[] {
  const { rules } = v;
  const keys = Object.keys(inp) as InputKey[];
  const mean = Object.fromEntries(keys.map((k) => [k, inp[k].mean])) as Point;
  const ones = chosen.map(() => 1);
  const at = physics(mean, rules, chosen, ones);
  const variance = { dv: 0, gas: 0, heat: 0, wet: 0 };
  const add = (hi: typeof at, lo: typeof at) => {
    // Half the swing between one sigma up and one sigma down is that input's share of the spread.
    for (const k of REQS) variance[k] += ((marginOf(k, hi[k]) - marginOf(k, lo[k])) / 2) ** 2;
  };
  for (const k of keys) {
    const s = inp[k].sd;
    if (s > 0) add(physics({ ...mean, [k]: mean[k] + s }, rules, chosen, ones), physics({ ...mean, [k]: mean[k] - s }, rules, chosen, ones));
  }
  const d = rules.delivery / 100;
  if (d > 0) chosen.forEach((_, i) => {
    add(physics(mean, rules, chosen, ones.map((o, j) => (j === i ? 1 + d : o))), physics(mean, rules, chosen, ones.map((o, j) => (j === i ? 1 - d : o))));
  });
  return REQS.map((key) => {
    const margin = marginOf(key, at[key]);
    const sd = Math.sqrt(variance[key]);
    const chance = sd > 0 ? normalCdf(margin / sd) : margin >= 0 ? 1 : 0;
    return { key, ...at[key], margin, sd, chance, ok: chance >= rules.bar / 100 };
  });
}
