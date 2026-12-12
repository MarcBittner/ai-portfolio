import { review } from "./review.ts";
import { checkNotice, templateNotice } from "./notice.ts";
import { CASES, NOTICE_CASES } from "./eval-cases.ts";
import { BASE, CONSUMERS, SAMPLES } from "./samples.ts";

export function runEval() {
  const classes = new Map<string, { cases: number; hit: number; falseAlarms: number }>();
  const row = (k: string) => classes.get(k) ?? classes.set(k, { cases: 0, hit: 0, falseAlarms: 0 }).get(k)!;
  const failures: string[] = [];
  for (const c of CASES) {
    const next = structuredClone(BASE);
    c.change(next);
    const r = review(BASE, next, c.description ?? "", CONSUMERS);
    const got = new Set(r.findings.map((f) => f.kind as string));
    if (r.injection) got.add("injection");
    for (const k of c.expect) {
      row(k).cases++;
      if (got.has(k)) row(k).hit++;
    }
    for (const k of got) if (!c.expect.includes(k)) row(k).falseAlarms++;
    if (r.verdict !== c.verdict) failures.push(`${c.name}: verdict ${r.verdict}, expected ${c.verdict}`);
  }
  const breaking = review(BASE, SAMPLES[0].spec, SAMPLES[0].description, CONSUMERS);
  const teams = CONSUMERS.map((c) => c.team);
  const notices = NOTICE_CASES.map((n) => ({ name: n.name, rejected: checkNotice(n.text ?? templateNotice(breaking), breaking, teams).length > 0, shouldReject: n.reject }));
  for (const n of notices) if (n.rejected !== n.shouldReject) failures.push(`notice check: ${n.name}`);
  const table = [...classes].map(([kind, v]) => ({ kind, ...v })).sort((a, b) => a.kind.localeCompare(b.kind));
  for (const t of table) if (t.hit < t.cases || t.falseAlarms) failures.push(`${t.kind}: ${t.hit}/${t.cases}, ${t.falseAlarms} false alarm(s)`);
  return { changes: CASES.length, table, notices, failures, pass: failures.length === 0 };
}

if (process.argv[1]?.endsWith("eval.ts")) {
  const r = runEval();
  console.table(r.table);
  console.table(r.notices);
  if (!r.pass) console.error(r.failures.join("\n"));
  process.exit(r.pass ? 0 : 1);
}
