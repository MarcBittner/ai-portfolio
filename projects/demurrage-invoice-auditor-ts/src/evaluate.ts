import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { checkLetter, ruleRead } from "./ai.ts";
import { ingest } from "./feeds.ts";
import { audit, auditLine, RULES } from "./rules.ts";
import type { LineResult } from "./rules.ts";
import { EDGE, NOTICES, SAMPLE, SAMPLE_TOTALS } from "./truth.ts";
import type { Want } from "./truth.ts";

export interface RuleScore {
  rule: string;
  expected: number;
  found: number;
  correct: number;
}

export interface EvalReport {
  cases: number;
  perRule: RuleScore[];
  notices: string;
  inventedAmountRefused: boolean;
  failures: string[];
  passed: boolean;
}

function* cases(): Generator<[string, LineResult, Want]> {
  const sample = new Map(audit(ingest().events).lines.map((r) => [r.line, r]));
  for (const [lid, want] of Object.entries(SAMPLE)) yield [lid, sample.get(lid)!, want];
  for (const e of EDGE) yield [e.name, auditLine(e.line, ingest(e.rows, []).events, [], [], e.issued), e.want];
}

export function evaluate(): EvalReport {
  const per: Record<string, RuleScore> = {};
  for (const rule of Object.keys(RULES)) per[rule] = { rule, expected: 0, found: 0, correct: 0 };
  const failures: string[] = [];
  let n = 0;
  for (const [name, got, [verdict, wantRules, allowed]] of cases()) {
    n += 1;
    const gotRules = new Set(got.findings.map((f) => f.rule));
    for (const r of wantRules) {
      per[r].expected += 1;
      if (gotRules.has(r)) per[r].correct += 1;
    }
    for (const r of gotRules) per[r].found += 1;
    const same = got.verdict === verdict && got.allowed === allowed && gotRules.size === wantRules.length && wantRules.every((r) => gotRules.has(r));
    if (!same) failures.push(`${name}: got ${got.verdict} ${JSON.stringify([...gotRules].sort())} $${got.allowed}`);
  }
  let noticesOk = 0;
  for (const [text, want] of NOTICES) {
    const p = ruleRead(text);
    const got = p ? [p.from, p.to] : null;
    const ok = JSON.stringify(got) === JSON.stringify(want);
    if (ok) noticesOk += 1;
    else failures.push(`notice '${text}': got ${JSON.stringify(got)}`);
  }
  const result = audit(ingest().events);
  for (const [k, v] of Object.entries(SAMPLE_TOTALS)) {
    const got = result.totals[k as keyof typeof SAMPLE_TOTALS];
    if (got !== v) failures.push(`total ${k}: got ${got} want ${v}`);
  }
  const inventedAmountRefused = !checkLetter("We dispute $9,999 of this invoice.", result)[0];
  if (!inventedAmountRefused) failures.push("a letter with an invented amount was accepted");
  return {
    cases: n,
    perRule: Object.values(per).filter((p) => p.expected || p.found),
    notices: `${noticesOk}/${NOTICES.length}`,
    inventedAmountRefused,
    failures,
    passed: failures.length === 0,
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const out = evaluate();
  console.log(`${"rule".padEnd(16)}${"expected".padStart(9)}${"found".padStart(7)}${"correct".padStart(9)}`);
  for (const p of out.perRule) console.log(`${p.rule.padEnd(16)}${String(p.expected).padStart(9)}${String(p.found).padStart(7)}${String(p.correct).padStart(9)}`);
  console.log(`cases ${out.cases}, notices ${out.notices}, gate ${out.passed ? "PASS" : "FAIL"}`);
  for (const f of out.failures) console.log(`  ${f}`);
  process.exit(out.passed ? 0 : 1);
}
