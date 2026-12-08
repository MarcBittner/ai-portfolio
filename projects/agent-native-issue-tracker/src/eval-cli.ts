import { gate, report, VERSIONS } from "./eval";

const r = report();
for (const v of r.versions) {
  console.log(`${v.version.padEnd(14)} team ${v.teamCorrect}/${v.n} (wrong ${v.teamWrong}, triage ${v.teamHeld})  priority ${v.priorityCorrect}/${v.n} (wrong ${v.priorityWrong})  type ${v.typeCorrect}/${v.n}  urgent missed ${v.urgentMisses}`);
}
for (const v of VERSIONS) {
  const g = gate(v);
  console.log(`gate ${v}: ${g.passed ? "PASS" : "BLOCKED"}${g.reasons.length ? " - " + g.reasons.join(" | ") : ""}`);
}
console.log("digest", r.digest);
if (!gate(r.production as (typeof VERSIONS)[number]).passed) process.exit(1);
