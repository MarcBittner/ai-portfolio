import type { Advice, Answer, Group, Product, Result, Review, Setup } from "./types";

export const usd = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const count = (n: number) => n.toLocaleString("en-US");

export const STATUS: Record<string, { mark: string; text: string; tone: string }> = {
  ready: { mark: "✓", text: "Tests hold", tone: "good" },
  "sign-off": { mark: "◷", text: "Review needed", tone: "warn" },
  unclear: { mark: "?", text: "Too few cases", tone: "warn" },
  untested: { mark: "○", text: "Not tested", tone: "warn" },
  worse: { mark: "✕", text: "Fails a test", tone: "bad" },
  unfit: { mark: "✕", text: "Too slow or too big", tone: "bad" },
  "not allowed": { mark: "✕", text: "Not allowed", tone: "bad" },
  wait: { mark: "‖", text: "Waits", tone: "quiet" },
};

/** Only what changes between two choices, worded as the server words it. */
export function step(before: string, after: string): string {
  if (after === "Wait") return "waits";
  if (before === "Wait") return `starts on ${after}`;
  const a = before.split(", "), b = after.split(", ");
  const gone: Record<string, string> = { rented: "back on your own GPUs", "prompt cache": "no prompt cache" };
  return `now ${[...b.filter((x) => !a.includes(x)), ...a.filter((x) => gone[x] && !b.includes(x)).map((x) => gone[x])].join(", ")}`;
}

export type Change = { title: string; cost: string; moves: string[] };

/** What an edit did to the advice, in the reader's terms. */
export function changes(title: string, before: Answer, after: Answer, names: Record<string, string>): Change {
  const costs = [before, after].map((a) => (a.problem ? null : a.plans[2].cost));
  const cost =
    costs[1] === null ? "No plan fits any more."
    : costs[0] === null ? `A plan fits again, at ${usd(costs[1])} a week.`
    : costs[0] === costs[1] ? `The weekly cost stays at ${usd(costs[1])}.`
    : `Weekly cost ${usd(costs[0])} → ${usd(costs[1])}.`;
  const was = new Map<string, Advice>(before.advice.map((a) => [a.id, a]));
  const moves = after.advice.flatMap((a) => {
    const old = was.get(a.id);
    if (!old) return before.problem ? [] : [`${names[a.id]} ${a.choice === "Wait" ? "is new and waits" : `is new on ${a.choice}`}`];
    if (old.option !== a.option) return [`${names[a.id]} ${step(old.choice, a.choice)}`];
    return old.gpus !== a.gpus ? [`${names[a.id]}: ${old.gpus} → ${a.gpus} ${a.gpu}`] : [];
  });
  return { title, cost, moves };
}

export const sameTests = (a: Setup | Result, b: Setup | Result) =>
  a.model === b.model && a.precision === b.precision && a.context === b.context;

export function saveResult(p: Product, setup: Setup, groups: Group[], guardrail: Group): Product {
  const result: Result = { model: setup.model, precision: setup.precision, context: setup.context, groups, guardrail };
  const rest = p.results.filter((r) => !sameTests(r, setup));
  return { ...p, results: sameTests(setup, p.setups[0]) ? [result, ...rest] : [...rest, result] };
}

export function emptyResult(p: Product): { groups: Group[]; guardrail: Group } {
  const base = p.results.find((r) => sameTests(r, p.setups[0]));
  const names = base?.groups.map((g) => g.name)
    ?? (p.data === "customer" ? ["English, under 62", "English, 62 and over", "Spanish"] : ["Short questions", "Long questions"]);
  const blank = (name: string, total: number) => ({ name, passed: 0, total });
  return {
    groups: names.map((n, i) => blank(n, base?.groups[i].total ?? 1000)),
    guardrail: blank(base?.guardrail.name ?? "Attack prompts refused", base?.guardrail.total ?? 1000),
  };
}

export type NewProduct = {
  name: string; owner: string; model: string; tier: 1 | 2 | 3; data: "customer" | "internal";
  fields: Record<string, number>;
};

export function toProduct(r: Review, n: NewProduct): Product {
  const f = n.fields;
  const context = Math.max(4000, Math.ceil((f.prompt_p95 + f.output) / 4000) * 4000);
  const setups = r.load_tests.filter((t) => t.model === n.model).slice(0, 10)
    .map((t) => ({ model: t.model, precision: t.precision, gpu: t.gpu, context, cache: false, signed_on: null }));
  const base = n.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "product";
  let id = base;
  for (let i = 2; r.products.some((p) => p.id === id); i++) id = `${base}-${i}`;
  return {
    id, name: n.name.trim(), owner: n.owner.trim() || "Not named", stage: "launch", tier: n.tier, data: n.data,
    asked: { gpu: r.gpus[0].id, count: f.asked },
    traffic: { peak_rps: f.peak_rps, load_factor: 0.35, prompt: f.prompt, prompt_p95: f.prompt_p95, output: f.output, prefix: 0 },
    first_word_ms: f.first_word_ms, gap_ms: f.gap_ms, value_per_week: f.value_per_week, floor_pct: 80,
    setups, results: [], hold: null,
  };
}

const FAULTS: [string[], string][] = [
  [["worse"], "fail a test"], [["unclear", "untested"], "not proven"], [["sign-off"], "not reviewed"], [["unfit", "not allowed"], "cannot serve"],
];
export const faults = (statuses: string[]): string =>
  FAULTS.map(([s, text]) => [statuses.filter((x) => s.includes(x)).length, text] as const)
    .filter(([n]) => n).map(([n, text]) => `${n} ${text}`).join(", ");

/** Horizontal positions for the change plot, in percent of its width. */
export function scale(values: number[]): (v: number) => number {
  const low = Math.min(...values, 0), high = Math.max(...values, 0);
  const pad = (high - low || 1) * 0.06;
  return (v) => ((v - low + pad) / (high - low + 2 * pad)) * 100;
}
