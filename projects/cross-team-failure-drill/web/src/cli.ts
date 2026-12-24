import { readFileSync } from "node:fs";
import { parseDesign } from "./design";
import { review } from "./rules";
import { advise, drillName } from "./solve";

const args = process.argv.slice(2);
const frozen = args.filter((a) => a.startsWith("--frozen=")).map((a) => a.slice(9));
const file = args.find((a) => !a.startsWith("--"));
if (!file) {
  console.error('usage: npm run drill -- <design.yaml> [--frozen="Team name"]');
  process.exit(2);
}
const parsed = parseDesign(readFileSync(file, "utf8"));
if (!parsed.ok) {
  for (const p of parsed.problems) console.error(`${file}${p.line ? `:${p.line}` : ""}  ${p.text}`);
  process.exit(2);
}
const r = review(parsed.design);
for (const x of r.results) {
  console.log(`${x.findings.length ? "FAIL" : "pass"}  ${drillName(x.drill.leaf, x.drill.mode)}`);
  for (const f of x.findings) console.log(`      ${f.text}`);
}
if (r.failed) {
  const { plan, nearest, stuck, complete } = advise(parsed.design, frozen);
  const show = plan ?? nearest;
  if (plan) console.log(`\nLeast work that passes every drill (effort ${plan.effort}):`);
  else if (nearest) console.log(`\nNo plan keeps the promise. The shortest that can be kept is ${nearest.design.journey.promise_ms} ms (effort ${nearest.effort}):`);
  else if (!complete) console.log("\nThe design has too many combinations. The search stopped without a plan, so one may exist.");
  else if (stuck.length) console.log(`\nNo plan passes. No change allowed here fixes: ${stuck.map((d) => drillName(d.leaf, d.mode)).join("; ")}.`);
  else console.log("\nNo plan passes. Each drill can be fixed alone, but not all of them together.");
  for (const c of show?.changes ?? []) console.log(`  ${c.team}: ${c.service} to ${c.to}: ${c.what.join(", ")}`);
}
process.exit(r.failed ? 1 : 0);
