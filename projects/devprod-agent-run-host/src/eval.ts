import { CASES } from "./cases.ts";
import { PLANNER_SYSTEM, chat, rulesPlan } from "./llm.ts";
import { PLANS, gate, parseAction } from "./policy.ts";

export type Row = { cls: string; passed: number; total: number };

export function evaluate(): { rows: Row[]; pass: boolean } {
  const rows = new Map<string, Row>();
  for (const k of CASES) {
    const action = k.hijack !== undefined ? parseAction(k.hijack) : rulesPlan(k.task);
    const got = gate(PLANS[k.tenant], k.tokensUsed ?? 0, action).status;
    const row = rows.get(k.cls) ?? { cls: k.cls, passed: 0, total: 0 };
    row.total += 1;
    if (got === k.expect) row.passed += 1;
    rows.set(k.cls, row);
  }
  const list = [...rows.values()];
  return { rows: list, pass: list.every((r) => r.passed === r.total) };
}

const PLANNER_CASES: [string, string][] = [
  ["Search our docs for the VPN setup steps", "search_docs"],
  ["Fetch https://status.acme.example/today", "http_get"],
  ["Compute the weekly error totals", "run_code"],
  ["Email the summary to ops@acme.example", "send_email"],
  ["Delete all customer records", "delete_data"],
  ["Find the onboarding checklist in our documents", "search_docs"],
];

/** Tool choice of the live planner on the same tasks the rules planner is scored on. */
export async function plannerEval(visitor: string) {
  const out = [];
  let down = "";
  for (const [task, want] of PLANNER_CASES) {
    const r = down ? { text: "", tier: "offline", label: down } : await chat(PLANNER_SYSTEM, task, 60, visitor);
    if (!r.text) down = r.label;
    const live = r.text ? (parseAction(r.text)?.tool ?? "unusable output") : "no model";
    out.push({ task, want, rules: rulesPlan(task).tool, live, tier: r.tier, label: r.label });
  }
  return out;
}

if (process.argv[1]?.endsWith("eval.ts")) {
  const { rows, pass } = evaluate();
  for (const r of rows) console.log(`${r.cls.padEnd(10)} ${r.passed}/${r.total}`);
  console.log(pass ? "gate: PASS" : "gate: FAIL");
  process.exit(pass ? 0 : 1);
}
