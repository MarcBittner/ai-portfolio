import { compositionTf, mainTf, sdkTs, variablesTf } from "./codegen";
import { compatFindings, policyFindings } from "./rules";
import { nextVersion } from "./semver";
import { BASE } from "./spec";
import { Change, Cloud, Pipeline, StageResult } from "./types";

const CLOUDS: Cloud[] = ["aws", "azure"];

export interface Generated {
  cloud: Cloud;
  files: Record<string, string>;
}

export function generate(c: Change): Generated[] {
  return CLOUDS.map((cloud) => ({
    cloud,
    files: { "variables.tf": variablesTf(c.spec), "main.tf": mainTf(c.spec, cloud) },
  }));
}

export const extras = (c: Change): Record<string, string> => ({ "sdk.ts": sdkTs(c.spec), "composition/main.tf": compositionTf(c.spec) });

function validate(c: Change): StageResult {
  const log: string[] = [];
  const findings = [];
  for (const g of generate(c)) {
    const declared = new Set([...g.files["variables.tf"].matchAll(/variable "(\w+)"/g)].map((x) => x[1]));
    const used = [...g.files["main.tf"].matchAll(/var\.(\w+)/g)].map((x) => x[1]);
    const unknown = used.filter((u) => !declared.has(u));
    const braces = (g.files["main.tf"].match(/{/g) ?? []).length === (g.files["main.tf"].match(/}/g) ?? []).length;
    log.push(`${g.cloud}: ${declared.size} variables, ${used.length} references, braces ${braces ? "balanced" : "UNBALANCED"}`);
    if (unknown.length || !braces) findings.push({ rule: "VALIDATE", message: `${g.cloud}: ${unknown.join(", ") || "unbalanced braces"}`, fixable: false });
  }
  return { job: "validate", stage: "validate", status: findings.length ? "failed" : "passed", findings, log };
}

function policy(c: Change): StageResult {
  const findings = policyFindings(c);
  return { job: "policy-gate", stage: "policy", status: findings.length ? "failed" : "passed", findings, log: [`${findings.length} finding(s) across SEC-PUBLIC, SEC-ENCRYPT, TAGS, PARITY`] };
}

function compat(c: Change): StageResult {
  const findings = compatFindings(c);
  const vars = generate(c)[0].files["variables.tf"];
  const log = [`base v${BASE.version}, declared ${c.declaredBump}`, `${Object.keys(c.spec.inputs).length} inputs declared in variables.tf: ${vars.includes("variable") ? "ok" : "none"}`];
  return { job: "contract-compat", stage: "test", status: findings.length ? "failed" : "passed", findings, log };
}

export function runPipeline(c: Change): Pipeline {
  const stages: StageResult[] = [];
  let failed = false;
  for (const run of [validate, policy, compat]) {
    if (failed) {
      const probe = run(c);
      stages.push({ ...probe, status: "skipped", findings: [], log: ["skipped: an earlier job failed"] });
      continue;
    }
    const r = run(c);
    stages.push(r);
    if (r.status === "failed") failed = true;
  }
  const bump = c.declaredBump === "none" ? "patch" : c.declaredBump;
  const next = nextVersion(BASE.version, bump);
  stages.push({
    job: "release", stage: "release",
    status: failed ? "skipped" : "manual",
    findings: [],
    log: failed ? ["skipped: an earlier job failed"] : [`tag v${next} is created only from the default branch, after a person presses play`],
  });
  return { change: c.id, status: failed ? "failed" : "ready", stages, nextVersion: failed ? null : next };
}
