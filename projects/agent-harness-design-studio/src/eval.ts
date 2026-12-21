import { DEFAULT_CONFIG } from "./harness.ts";
import { runEval } from "./evals.ts";
import { COMPONENTS, lintScreen, PATTERNS, reviewAndFix, SAMPLE_SUBMISSION } from "./library.ts";
import { composePrototype, SAMPLE_BRIEFS } from "./prototype.ts";

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
let failed = 0;
const check = (ok: boolean, label: string, detail: string) => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${label}: ${detail}`);
  if (!ok) failed += 1;
};

const base = runEval(DEFAULT_CONFIG);
console.log(`Default steering: ${base.summary.passed}/${base.summary.checks} checks (${pct(base.summary.passRate)}), suggestion: ${base.suggestion ? base.suggestion.title : "none"}`);
if (base.suggestion) {
  const after = runEval(base.suggestion.config);
  check(after.summary.passed > base.summary.passed, "steering suggestion improves the eval", `${base.summary.passed}/${base.summary.checks} -> ${after.summary.passed}/${after.summary.checks}`);
  check(after.suggestion === null, "suggested config is clean", after.suggestion ? "still has a suggestion" : "no remaining failures");
}

const catalog = new Set(COMPONENTS.map((c) => c.id));
const patterns = new Set(PATTERNS.map((p) => p.id));
for (const s of SAMPLE_BRIEFS) {
  const spec = composePrototype(s.brief);
  check(spec.components.length > 0 && spec.components.every((c) => catalog.has(c)), `prototype "${s.label}" composes library components`, `${spec.components.length} components`);
  check(spec.patterns.every((p) => patterns.has(p)), `prototype "${s.label}" cites known patterns`, spec.patterns.join(", "));
}

const before = lintScreen(SAMPLE_SUBMISSION);
const fix = reviewAndFix(SAMPLE_SUBMISSION);
check(before.issues.length >= 6, "sample AI-built screen trips the library rules", `${before.issues.length} issues, score ${before.score}`);
check(fix.passed && fix.score === 100, "library fix clears every rule", `score ${fix.score}, ${fix.replacements.length} replacements`);

if (failed) {
  console.error(`${failed} eval check(s) failed`);
  process.exit(1);
}
console.log("All eval checks passed.");
