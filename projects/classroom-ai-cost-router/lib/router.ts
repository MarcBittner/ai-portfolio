import { FEATURES, MODELS, type Feature, type Model } from "./catalog";
import { grade } from "./graders";
import { recorded } from "./recorded";

export function passRate(feature: Feature["id"], tier: Model["tier"]): number {
  const outs = recorded(feature, tier);
  return outs.filter((o) => grade(feature, o).every((c) => c.pass)).length / outs.length;
}

export const price = (m: Model, inTok: number, outTok: number) => (inTok * m.inPerM + outTok * m.outPerM) / 1e6;

export const ACTIONS = {
  "cache-repeat-prompts": "Serve repeated teacher prompts from a response cache",
  "trim-context": "Trim prompt context by 30% (summarise history, drop unused standards text)",
  "cap-tutor-output": "Cap tutor replies at 180 output tokens",
} as const;
export type ActionId = keyof typeof ACTIONS;

const SHORT: Record<ActionId, string> = {
  "cache-repeat-prompts": "the response cache",
  "trim-context": "the context trim",
  "cap-tutor-output": "the tutor reply cap",
};

export interface Proposal {
  id: ActionId;
  title: string;
  saves: number;
  alone: number;
  overlaps: string[];
}

export function savingReason(p: Proposal): string | null {
  if (!p.overlaps.length || Math.round(p.saves) === Math.round(p.alone)) return null;
  const usd = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
  return `${usd(p.alone)} on its own, ${usd(p.saves)} now because ${p.overlaps.join(" and ")} ${p.overlaps.length > 1 ? "were" : "was"} approved first and the savings overlap`;
}

export interface Scenario {
  floor: number;
  backToSchool: boolean;
  down: string[];
  budget: number;
  actions: ActionId[];
}

export const DEFAULTS: Scenario = { floor: 0.9, backToSchool: false, down: [], budget: 50_000, actions: [] };

export interface Route {
  feature: Feature["id"];
  name: string;
  audience: Feature["audience"];
  model: string | null;
  provider: string | null;
  passRate: number;
  floor: number;
  meetsFloor: boolean;
  requests: number;
  cost: number;
  allLarge: number;
  costPer1k: number;
  p95Ms: number;
}

// Student-facing output has no human reviewer, so its floor never drops below this.
export const STUDENT_FLOOR = 0.9;

export function route(f: Feature, s: Scenario): Route {
  const floor = f.audience === "student" ? Math.max(s.floor, STUDENT_FLOOR) : s.floor;
  const requests = f.monthlyRequests * (s.backToSchool ? f.seasonal : 1);
  const inTok = f.inTokens * (s.actions.includes("trim-context") ? 0.7 : 1);
  const outTok = s.actions.includes("cap-tutor-output") && f.id === "student-tutor" ? Math.min(f.outTokens, 180) : f.outTokens;
  const billed = requests * (s.actions.includes("cache-repeat-prompts") && f.audience === "teacher" ? 1 - f.cacheable : 1);

  const up = MODELS.filter((m) => !s.down.includes(m.provider));
  const cheapest = [...up].sort((a, b) => price(a, inTok, outTok) - price(b, inTok, outTok));
  const clears = cheapest.find((m) => passRate(f.id, m.tier) >= floor);
  // Nothing clears the floor: serve the best available and flag it rather than silently downgrading.
  const pick = clears ?? [...cheapest].sort((a, b) => passRate(f.id, b.tier) - passRate(f.id, a.tier))[0];
  const large = MODELS.find((m) => m.id === "a-large")!;
  const cost = pick ? billed * price(pick, inTok, outTok) : 0;
  return {
    feature: f.id, name: f.name, audience: f.audience,
    model: pick?.id ?? null, provider: pick?.provider ?? null,
    passRate: pick ? passRate(f.id, pick.tier) : 0, floor, meetsFloor: !!clears,
    requests, cost, allLarge: requests * price(large, f.inTokens, f.outTokens),
    costPer1k: (cost / requests) * 1000, p95Ms: pick?.p95Ms ?? 0,
  };
}

export function plan(s: Scenario) {
  const routes = FEATURES.map((f) => route(f, s));
  const total = routes.reduce((n, r) => n + r.cost, 0);
  const allLarge = routes.reduce((n, r) => n + r.allLarge, 0);
  const used = total / s.budget;
  const level = used > 1 ? "breach" : used > 0.8 ? "warn" : "ok";
  const cost = (actions: ActionId[]) => FEATURES.reduce((n, f) => n + route(f, { ...s, actions }).cost, 0);
  const saving = (a: ActionId, given: ActionId[]) => cost(given) - cost([...given, a]);
  const proposals: Proposal[] = (Object.keys(ACTIONS) as ActionId[])
    .filter((a) => !s.actions.includes(a))
    .map((a) => {
      const alone = saving(a, []);
      const overlaps = s.actions.filter((b) => Math.round(saving(a, [b])) !== Math.round(alone)).map((b) => SHORT[b]);
      return { id: a, title: ACTIONS[a], saves: saving(a, s.actions), alone, overlaps };
    })
    .filter((p) => p.saves > 0)
    .sort((a, b) => b.saves - a.saves);
  // Day of a 30-day month on which cumulative spend passes the budget.
  const exhaustedDay = used > 1 ? Math.ceil(30 / used) : null;
  return { routes, total, allLarge, budget: s.budget, used, level, exhaustedDay, proposals };
}

export function parseScenario(raw: unknown): Scenario {
  const r = (raw ?? {}) as Partial<Record<keyof Scenario, unknown>>;
  const num = (v: unknown, d: number, lo: number, hi: number) => (typeof v === "number" && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : d);
  const strings = (v: unknown) => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);
  return {
    floor: num(r.floor, DEFAULTS.floor, 0.5, 1),
    backToSchool: r.backToSchool === true,
    down: strings(r.down),
    budget: num(r.budget, DEFAULTS.budget, 1000, 10_000_000),
    actions: [...new Set(strings(r.actions))].filter((a): a is ActionId => a in ACTIONS),
  };
}
