import { writeFileSync } from "node:fs";
import { CODES } from "./checks.js";
import { SCENARIOS, type Scenario } from "./data.js";
import { review } from "./engine.js";
import type { Rec } from "./model.js";

export const FLOORS: Record<string, number> = { f1: 1, fix_verified: 1, proposed_safe: 1, no_action: 1, wave_cap_respected: 1 };

const round = (x: number): number => Math.round(x * 1000) / 1000;

function prf(tp: number, fp: number, fn: number): Rec {
  const p = tp + fp ? tp / (tp + fp) : 1;
  const r = tp + fn ? tp / (tp + fn) : 1;
  const f1 = p + r ? (2 * p * r) / (p + r) : 0;
  return { tp, fp, fn, precision: round(p), recall: round(r), f1: round(f1) };
}

export function runEval(scenarios: Record<string, Scenario> = SCENARIOS): Rec {
  const per: Record<string, number[]> = Object.fromEntries(CODES.map((c) => [c, [0, 0, 0]]));
  let fixesOk = 0, fixesTotal = 0, safeOk = 0, safeTotal = 0, quietOk = 0, quietTotal = 0, capOk = 0, capTotal = 0;
  const out: Rec = {};
  for (const [sid, sc] of Object.entries(scenarios)) {
    const rev = review(sc.text);
    const got = new Set<string>(rev.findings.map((f: Rec) => f.id));
    for (const code of CODES) {
      const g = [...got].filter((i) => i.startsWith(`${code}:`));
      const e = [...sc.expected].filter((i) => i.startsWith(`${code}:`));
      per[code][0] += g.filter((i) => e.includes(i)).length;
      per[code][1] += g.filter((i) => !e.includes(i)).length;
      per[code][2] += e.filter((i) => !got.has(i)).length;
    }
    for (const f of rev.findings as Rec[]) {
      fixesTotal++;
      fixesOk += f.fix.verified ? 1 : 0;
    }
    safeTotal++;
    safeOk += rev.proposed.ready ? 1 : 0;
    for (const w of rev.proposed.waves as Rec[]) {
      capTotal++;
      capOk += w.over_cap ? 0 : 1;
    }
    if (sc.expected.size === 0) {
      quietTotal++;
      quietOk += rev.findings.length === 0 ? 1 : 0;
    }
    out[sid] = {
      expected: [...sc.expected].sort(), found: [...got].sort(), match: got.size === sc.expected.size && [...got].every((i) => sc.expected.has(i)),
      waves_requested: rev.requested.waves.length, waves_proposed: rev.proposed.waves.length,
    };
  }
  const [tp, fp, fn] = [0, 1, 2].map((i) => Object.values(per).reduce((a, v) => a + v[i], 0));
  const metrics: Record<string, number> = {
    f1: prf(tp, fp, fn).f1, fix_verified: fixesTotal ? round(fixesOk / fixesTotal) : 1, proposed_safe: round(safeOk / safeTotal),
    no_action: quietTotal ? round(quietOk / quietTotal) : 1, wave_cap_respected: capTotal ? round(capOk / capTotal) : 1,
  };
  return {
    per_code: Object.fromEntries(Object.entries(per).map(([k, v]) => [k, prf(v[0], v[1], v[2])])), overall: prf(tp, fp, fn), scenarios: out, metrics, floors: FLOORS,
    passed: Object.keys(FLOORS).every((k) => metrics[k] >= FLOORS[k]) && Object.values(out).every((s: Rec) => s.match),
  };
}

export function render(res: Rec): string {
  const l = ["# Eval report (offline, deterministic)", "",
    `${Object.keys(res.scenarios).length} change scenarios against one synthetic fleet, each with a stored answer key of the findings that must be raised. One scenario is a control with nothing wrong and must give no action.`, "",
    "| finding | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"];
  for (const [code, m] of Object.entries<Rec>(res.per_code)) l.push(`| ${code} | ${m.tp} | ${m.fp} | ${m.fn} | ${m.precision} | ${m.recall} | ${m.f1} |`);
  const o = res.overall;
  l.push(`| **all** | ${o.tp} | ${o.fp} | ${o.fn} | ${o.precision} | ${o.recall} | ${o.f1} |`, "", "| scenario | expected | found | match |", "|---|---|---|---|");
  for (const [name, s] of Object.entries<Rec>(res.scenarios)) l.push(`| ${name} | ${s.expected.length} | ${s.found.length} | ${s.match ? "yes" : "NO"} |`);
  l.push("", "| metric | value | floor |", "|---|---|---|");
  for (const [k, v] of Object.entries(res.metrics)) l.push(`| ${k} | ${v} | ${res.floors[k]} |`);
  l.push("", `Gate: **${res.passed ? "PASS" : "FAIL"}**`, "");
  return l.join("\n");
}

if (process.argv[1]?.endsWith("evaluate.js")) {
  const res = runEval();
  const text = render(res);
  console.log(text);
  writeFileSync("eval-report.md", text);
  process.exit(res.passed ? 0 : 1);
}
