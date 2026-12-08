import { gate, report, VERSIONS } from "./eval";

const r = report();
for (const v of r.versions) {
  console.log(`${v.version.padEnd(18)} correct ${v.correct}/${v.n}  review ${Math.round(v.reviewRate * 100)}%  wrong ${v.wrong}  minutes billed in error ${v.minutesBilledInError}`);
}
for (const v of VERSIONS) {
  const g = gate(v);
  console.log(`gate ${v}: ${g.passed ? "PASS" : "BLOCKED"}${g.reasons.length ? " - " + g.reasons.join(" | ") : ""}`);
}
console.log("digest", r.digest);
if (!gate(r.production).passed) process.exit(1);
