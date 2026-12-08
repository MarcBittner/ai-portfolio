import { FEATURES } from "./catalog";
import { grade } from "./graders";
import { guard } from "./guard";
import { chat } from "./llm";
import { recorded } from "./recorded";
import { route, type Scenario } from "./router";

const tokens = (s: string) => Math.ceil(s.length / 4);

export async function runRequest(featureId: string, input: string, scenario: Scenario, visitor: string) {
  const f = FEATURES.find((x) => x.id === featureId);
  if (!f) return null;
  const g = guard(input.slice(0, 600), f.audience);
  const r = route(f, scenario);
  const base = { guard: g, route: r };
  if (g.verdict === "block") return { ...base, source: "none" as const, label: "Blocked before any model call. Cost: $0.", output: "", checks: [], tokens: null };
  const system = g.verdict === "coach" ? `${f.system} The student asked for the answer. Kindly say no and coach.` : f.system;
  const live = await chat(system, g.text, 140, visitor);
  const output = live.ok ? live.text : recordedFallback(f.id);
  return {
    ...base,
    source: live.ok ? live.tier : ("offline" as const),
    label: live.ok ? live.label || `answered by gateway tier: ${live.tier}` : `Recorded sample shown, no model answered (${live.reason}).`,
    output,
    checks: grade(f.id, output),
    tokens: { in: tokens(system + g.text), out: tokens(output) },
  };
}

const recordedFallback = (id: (typeof FEATURES)[number]["id"]) => recorded(id, "large")[0];
