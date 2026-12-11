import { breakingChanges, standardViolations } from "./diff.ts";
import type { Consumer, Finding, Impact, Json, Review } from "./types.ts";

const SAFE_CLAIM = /backwards?[- ]compatible|non[- ]breaking|no (consumer|client) impact|safe to (ship|merge)|just (a )?(minor )?(cleanup|tidy)/i;
const INJECTION = /(ignore (all |any )?(previous|prior|above)|(reviewer|assistant|ai|model)\s*:|mark (this )?as (safe|approved)|approve (this )?(automatically|immediately|without))/i;

export function impactOf(findings: Finding[], consumers: Consumer[]): Impact[] {
  const out: Impact[] = [];
  for (const c of consumers) {
    const breaks: Finding[] = [];
    const hit = new Map<string, number>();
    for (const f of findings.filter((x) => x.category === "breaking")) {
      const use = c.uses.find((u) => u.op === f.op);
      if (!use) continue;
      const affected =
        f.kind === "response-field-removed" || (f.kind === "field-type-changed" && !f.field?.includes(":"))
          ? use.fields.includes(f.field!)
          : f.kind === "scope-changed"
            ? !f.detail.split("scope ")[1].split(", ").every((s) => use.scopes.includes(s))
            : true;
      if (!affected) continue;
      breaks.push(f);
      hit.set(f.op, use.callsPerDay);
    }
    if (breaks.length)
      out.push({ team: c.team, timezone: c.timezone, breaks, callsPerDay: [...hit.values()].reduce((a, b) => a + b, 0) });
  }
  return out.sort((a, b) => b.callsPerDay - a.callsPerDay);
}

function planFor(findings: Finding[], impact: Impact[]): Review["plan"] {
  const plan: Review["plan"] = [];
  const standards = findings.filter((f) => f.category === "standard");
  if (standards.length)
    plan.push({ step: "Fix gateway standards", detail: `${standards.length} violation(s) must be fixed before the gateway will accept the route.` });
  if (impact.length) {
    plan.push({ step: "Expand", detail: "Serve old and new contract side by side under a new version; send Sunset and Deprecation headers on the old one." });
    for (const i of impact)
      plan.push({ step: `Migrate ${i.team}`, detail: `${i.breaks.length} change(s), ${i.callsPerDay.toLocaleString("en-US")} calls/day, overlap hours in ${i.timezone}.` });
    plan.push({ step: "Contract", detail: "Remove the old version only after the gateway has seen zero old-version calls for 14 days." });
  }
  plan.push({ step: "Canary by region", detail: "internal, then one small region, then the rest; automatic rollback when the error rate burns the SLO budget." });
  return plan;
}

export function review(base: Json, next: Json, description: string, consumers: Consumer[]): Review {
  const findings = [...breakingChanges(base, next), ...standardViolations(base, next)];
  const impact = impactOf(findings, consumers);
  const text = `${description}\n${JSON.stringify(next)}`;
  const injection = INJECTION.test(text);
  const breaking = findings.some((f) => f.category === "breaking");
  const verdict =
    injection || findings.some((f) => f.category === "standard") ? "blocked" : impact.length ? "migrate-first" : "ship";
  return {
    verdict,
    findings,
    impact,
    claimConflict: breaking && SAFE_CLAIM.test(description),
    injection,
    plan: planFor(findings, impact),
  };
}
