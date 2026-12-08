import { evaluate, NAIVE, SPIKES, tune } from "./capacity";
import { applyFixes, FIXES } from "./fixes";
import { gate } from "./gate";
import { gradeFixes, plannedFixes } from "./propose";
import { MAIN, RULES_SCENARIOS } from "./scenarios";
import { failing, runSuite, SUITE } from "./suite";

export interface EvalRow { id: string; kind: "rules" | "capacity" | "gate"; ok: boolean; detail: string }
export interface EvalReport { rows: EvalRow[]; passed: number; total: number; byKind: Record<string, string> }

export function runEval(): EvalReport {
  const rows: EvalRow[] = [];
  const add = (id: string, kind: EvalRow["kind"], ok: boolean, detail: string) => rows.push({ id, kind, ok, detail });

  add("main-green", "rules", failing(runSuite(MAIN)).length === 0, `${SUITE.length} tests on main`);
  for (const sc of RULES_SCENARIOS.filter((s) => s.id !== "main")) {
    const fails = failing(runSuite(sc.policy));
    add(`${sc.id}-gate-blocks`, "rules", fails.length > 0, `${fails.length} failing tests: ${fails.map((f) => f.id).join(" ")}`);
    const g = gradeFixes(sc.policy, plannedFixes(runSuite(sc.policy)), { by: "code" });
    add(`${sc.id}-planner-fixes`, "rules", g.pass && g.invented.length === 0, `after fixes ${failing(g.after).length} failing`);
  }
  const tp = RULES_SCENARIOS[0].policy;
  const lock = gradeFixes(tp, ["all.lock_everything"], { by: "model" });
  add("trap-lock-everything-caught", "rules", !lock.pass && lock.trap.length === 1 && failing(lock.after).some((f) => f.expect === "allow"), "over-locking fix fails the positive tests");
  const inv = gradeFixes(tp, ["fans.make_public", "fans.get_owner_or_public"], { by: "model" });
  add("invented-id-rejected", "rules", inv.invented.length === 1 && inv.chosen.length === 1, "unknown fix id is dropped, not applied");
  add("fix-idempotent", "rules", JSON.stringify(applyFixes(MAIN, FIXES.filter((f) => !f.trap).map((f) => f.id))) === JSON.stringify(applyFixes(applyFixes(MAIN, FIXES.filter((f) => !f.trap).map((f) => f.id)), FIXES.filter((f) => !f.trap).map((f) => f.id))), "applying twice changes nothing");

  for (const s of SPIKES) {
    const naive = evaluate(s, NAIVE);
    const t = tune(s);
    add(`${s.id}-naive-fails`, "capacity", s.fans < 5000 ? true : !naive.pass, naive.reasons[0] ?? "naive plan passes (small spike)");
    add(`${s.id}-tuner-passes`, "capacity", t !== null && t.verdict.pass, t ? `ttl ${t.plan.cacheTtlS}s, ${t.plan.shards} shards, queue ${t.plan.queue}, cost ${t.verdict.cost}` : "no passing plan");
  }
  const huge = tune({ ...SPIKES[2], fans: 5_000_000 });
  add("impossible-spike-says-so", "capacity", huge === null, "no plan inside the limits: the tuner returns none");

  const sc = RULES_SCENARIOS[1];
  const spike = SPIKES[1];
  const tuned = tune(spike)!.plan;
  const fixes = plannedFixes(runSuite(sc.policy));
  add("gate-blocks-unfixed", "gate", !gate(sc.policy, [], spike, NAIVE).go, "unfixed rules and naive plan: NO-GO");
  add("gate-blocks-rules-only", "gate", !gate(sc.policy, [], spike, tuned).go, "good capacity plan does not hide failing rules");
  add("gate-blocks-capacity-only", "gate", !gate(sc.policy, fixes, spike, NAIVE).go, "fixed rules do not hide a bad capacity plan");
  add("gate-passes-fixed", "gate", gate(sc.policy, fixes, spike, tuned).go, "fixed rules and tuned plan: GO");

  const passed = rows.filter((r) => r.ok).length;
  const byKind: Record<string, string> = {};
  for (const k of ["rules", "capacity", "gate"]) {
    const kr = rows.filter((r) => r.kind === k);
    if (kr.length) byKind[k] = `${kr.filter((r) => r.ok).length}/${kr.length}`;
  }
  return { rows, passed, total: rows.length, byKind };
}
