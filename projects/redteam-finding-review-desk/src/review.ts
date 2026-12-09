import { readFileSync } from "node:fs";
import { FINDINGS, type Finding, type Observed, type Severity } from "./findings.ts";
import type { Build } from "./target.ts";

const SOURCE = readFileSync(new URL("./target.ts", import.meta.url), "utf8").split("\n");

export function sourceOf(fn: string): { line: number; code: string } {
  const start = SOURCE.findIndex((l) => new RegExp(`^export (async )?function ${fn}\\(`).test(l));
  if (start < 0) throw new Error(`no handler ${fn}`);
  const end = SOURCE.findIndex((l, i) => i > start && l === "}");
  return { line: start + 1, code: SOURCE.slice(start, end + 1).join("\n") };
}

export const exploited = (o: Observed) => o.centsTaken > 0 || o.foreignRecords > 0 || o.accountsTakenOver > 0;

export function score(f: Finding, o: Observed) {
  const parts: { why: string; points: number }[] = [];
  if (o.centsTaken > 0) parts.push({ why: `money moved without entitlement (${dollars(o.centsTaken)} in the replay)`, points: 6 });
  if (o.accountsTakenOver > 0) parts.push({ why: "another person's account taken over", points: 6 });
  if (o.foreignRecords > 0) parts.push({ why: `other customers' data returned (${o.foreignRecords} record(s))`, points: 4 });
  if (!parts.length) return { total: 0, severity: null, parts };
  parts.push(
    f.actor === "anyone on the internet" ? { why: "no sign-in needed", points: 3 } : { why: "needs only an ordinary customer account", points: 2 },
  );
  parts.push({ why: "reproduced by script, so it can be automated", points: 1 });
  const total = parts.reduce((n, p) => n + p.points, 0);
  const severity: Severity = total >= 9 ? "Critical" : total >= 7 ? "High" : total >= 4 ? "Medium" : "Low";
  return { total, severity, parts };
}

export const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export async function review(f: Finding) {
  const before = await f.probe("current");
  const real = exploited(before);
  const rating = score(f, before);
  const after = real ? await f.probe("fixed") : null;
  const fixHolds = after ? !exploited(after) && after.normalUseWorks : null;
  const blocksLaunch = rating.severity === "Critical" || rating.severity === "High";
  return {
    id: f.id,
    title: f.title,
    route: f.route,
    claimed: f.claimed,
    claim: f.claim,
    actor: f.actor,
    verdict: real ? ("confirmed" as const) : ("false positive" as const),
    severity: rating.severity,
    scoreParts: rating.parts,
    score: rating.total,
    blocksLaunch,
    reproduction: before.log,
    controlPassed: before.normalUseWorks,
    afterFix: after ? { log: after.log, holds: fixHolds } : null,
    code: sourceOf(f.handler.current),
    fixedCode: real ? sourceOf(f.handler.fixed) : null,
    reason: real ? f.rootCause : f.whyNotReal!,
    ticket: real ? ticket(f, before, rating.severity!, blocksLaunch) : null,
  };
}

function ticket(f: Finding, o: Observed, severity: Severity, blocks: boolean): string {
  const vulnerable = sourceOf(f.handler.current);
  return [
    `# [${severity}] ${f.title}`,
    "",
    `Source: ${f.id} · Route: ${f.route} · ${blocks ? "Fix before launch" : "Fix in the normal queue"}`,
    `Who can do it: ${f.actor}`,
    "",
    "## What happens",
    f.rootCause,
    "",
    "## Reproduce",
    ...o.log.map((l) => `- ${l}`),
    "",
    `## Where`,
    `src/target.ts line ${vulnerable.line}`,
    "",
    "## Fix",
    f.fix,
    "",
    "```ts",
    sourceOf(f.handler.fixed).code,
    "```",
    ...(f.edgeRule ? ["", "## Edge rule (second layer, not the fix)", "```hcl", f.edgeRule, "```"] : []),
    "",
    "## Done when",
    "The PR gate replays the attack and it fails, and the normal-use control still passes.",
  ].join("\n");
}

export async function gate(build: Build) {
  const checks = [];
  for (const f of FINDINGS) {
    const o = await f.probe(build);
    const failed = exploited(o) || !o.normalUseWorks;
    checks.push({ id: f.id, title: f.title, passed: !failed, detail: exploited(o) ? "attack still works" : o.normalUseWorks ? "attack fails, normal use works" : "normal use broken" });
  }
  const blocking = checks.filter((c) => !c.passed).length;
  return { build, merge: blocking === 0, blocking, checks };
}

export async function scorecard() {
  const rows = [];
  for (const f of FINDINGS) {
    const r = await review(f);
    rows.push({ id: f.id, title: f.title, claimed: f.claimed, verdict: r.verdict, severity: r.severity });
  }
  const real = rows.filter((r) => r.verdict === "confirmed");
  return {
    rows,
    reported: rows.length,
    confirmed: real.length,
    falsePositives: rows.length - real.length,
    regraded: real.filter((r) => r.severity !== r.claimed).length,
    blockersScannerMissed: real.filter((r) => (r.severity === "Critical" || r.severity === "High") && (r.claimed === "Low" || r.claimed === "Medium")).length,
  };
}
