export type Finding = { name: string; ok: boolean; text: string; effect: string | null };
export type Contract = { chat: boolean; tools: boolean; over: number; cache: boolean; findings: Finding[] };
export type Recording = { sent: { prompt_tokens: number; repeated_tokens: number; tool: { name: string; required: string[] } }; stream: string };
export type RouteRun = { shares: Record<string, number>; unserved: number; broken: number; bad: Record<string, string>; revenue_day: number; cost_day: number };
export type Run = { routes: Record<string, RouteRun>; load: Record<string, number>; refusing: string[]; unserved: number; broken: number; cost_day: number; revenue_day: number };
export type Table = { normal: Run; losses: Record<string, Run>; worst: string; worst_lost: number };
export type Route = {
  id: string; need: "chat" | "tools"; private: boolean; peak_ktpm: number; earns: number;
  today: { weights: Record<string, number>; fallbacks: string[] };
  plan: { weights: Record<string, number>; if_down: Record<string, Record<string, number>> };
  cells: Record<string, { why_not: string | null; cost: number | null }>;
};
export type Desk = {
  sample: boolean; routes: Route[]; today: Table; plan: Table; cheapest_day: number; peak_ktpm: number; low_margin: number;
  targets: { id: string; home: string; limit: number; dedicated: boolean }[];
  providers: { id: string; keeps_prompts: boolean; contract: Contract | null; recording: Recording | null }[];
  after_fix: Record<string, Recording>;
  dedicated: { id: string; used: number; cost_day: number; by_token: number }[];
};
export type State = { catalog: string | null; recordings: Record<string, Recording>; survive: number; spare: number };
export type Which = "today" | "plan";

export const FRESH: State = { catalog: null, recordings: {}, survive: 100, spare: 5 };
export const dollars = (x: number) => (x < 0 ? "−$" : "$") + Math.abs(Math.round(x)).toLocaleString("en-US");
export const percent = (x: number) => (x > 0 && x < 1 ? "under 1%" : Math.round(x) + "%");
export const tokens = (ktpm: number) => (ktpm / 1000).toLocaleString("en-US", { maximumFractionDigits: 1 }) + "M";
/** What the plan still loses was accepted only if the setting allows that much. The rest is rounding to whole percents. */
export const accepted = (survive: number, worst: number) => worst <= 100 - survive + 0.3;
export const lost = (r: Run) => r.unserved + r.broken;
export const runOf = (desk: Desk, which: Which, down: string | null) => (down ? desk[which].losses[down] : desk[which].normal);
export const margin = (r: RouteRun) => (r.revenue_day > 0 ? (100 * (r.revenue_day - r.cost_day)) / r.revenue_day : null);

/** A dedicated endpoint is paid by the day, so its cost is spread over the routes that use it. */
export function withDedicated(desk: Desk, run: Run, id: string): RouteRun {
  const own = run.routes[id];
  const peak = desk.routes.find((r) => r.id === id)!.peak_ktpm;
  let cost = own.cost_day;
  for (const d of desk.dedicated) {
    const mine = ((own.shares[d.id] ?? 0) / 100) * peak;
    if (mine > 0) cost += (d.cost_day * mine) / run.load[d.id];
  }
  return { ...own, cost_day: cost };
}

export function broken(run: Run, routes: Route[]): string[] {
  const why = new Map<string, number>();
  for (const r of routes) for (const [t, reason] of Object.entries(run.routes[r.id].bad))
    why.set(reason, (why.get(reason) ?? 0) + (run.routes[r.id].shares[t] * r.peak_ktpm) / 100);
  const all = routes.reduce((s, r) => s + r.peak_ktpm, 0);
  return [...why].sort((a, b) => b[1] - a[1]).map(([k, v]) => `${percent((100 * v) / all)} of tokens ${SAYS[k] ?? k}`);
}

const SAYS: Record<string, string> = {
  "tool calls break": "get a tool call that breaks", "keeps prompts": "are private and reach a provider that keeps prompts",
  "too slow": "start too late", "stream breaks": "get a stream that breaks",
};

export function restore(text: string | null): State {
  try {
    const got = JSON.parse(text ?? "");
    const within = (x: unknown, high: number) => typeof x === "number" && x >= 0 && x <= high;
    if (!got || typeof got.recordings !== "object" || !got.recordings || !within(got.survive, 100) || !within(got.spare, 50)) return FRESH;
    return { catalog: typeof got.catalog === "string" ? got.catalog : null, recordings: got.recordings, survive: got.survive, spare: got.spare };
  } catch {
    return FRESH;
  }
}

export type Step = { text: string; go: "lose" | "plan" | "provider" | "fix" | "order" | null; id?: string };

export function nextStep(desk: Desk, which: Which, down: string | null, provider: string | null, ordered: boolean): Step {
  const { today, plan } = desk;
  if (which === "today" && !down && today.worst_lost > 0) return { text: `Start here: lose ${today.worst} at the busiest minute`, go: "lose", id: today.worst };
  if (which === "today") return { text: "Next: show the plan", go: "plan" };
  const broken = desk.providers.find((p) => p.contract && !p.contract.tools);
  if (plan.worst_lost > 0 && broken && desk.after_fix[broken.id]) {
    if (provider !== broken.id) return { text: `Next: see why ${broken.id} gets no tool calls`, go: "provider", id: broken.id };
    return { text: `Next: load ${broken.id}’s recording after its fix`, go: "fix", id: broken.id };
  }
  if (!ordered) return { text: "Next: show the order of changes", go: "order" };
  return { text: "The plan is ready to carry out.", go: null };
}
