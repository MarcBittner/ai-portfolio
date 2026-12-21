import { Added, ParsedDiff, parseDiff } from "./diff";
import { BadChange, Change, Finding, Stage, Verdict } from "./types";

const PHI = "patient|ssn|dob|birth|diagnos|mrn|epds|phq|medication|therap|note|insurance|member";
const PHI_RE = new RegExp(`\\b(${PHI})\\w*`, "i");
const LOG_RE = /(console\.(log|info|warn|error|debug)|logger\.\w+|print)\s*\(/;
const NET_RE = /(fetch|axios\.\w+|openai\.\w+|anthropic\.\w+|\.chat\.completions|\.messages\.create)\s*\(/;
const BAA_HOSTS = ["llm-gateway.internal", "vertex-baa.internal", "api.internal"];
const PHI_PATH = /(^|\/)(clinical|patients?|sessions?|intake|notes?|billing)(\/|\.|$)/i;
const SSN_RE = /\b\d{3}-\d{2}-\d{4}\b/;
const MRN_RE = /\bMRN[-: ]?\d{5,}\b/i;
const REAL_EMAIL_RE = /[\w.+-]+@(?!example\.(com|org|test)\b)[\w-]+\.(com|net|org)/i;

const isTest = (f: string) => /(^|\/)(test|tests|__tests__)\//.test(f) || /\.(test|spec)\.[jt]sx?$/.test(f);
const isSrc = (f: string) => /\.(ts|tsx|js|svelte|sql)$/.test(f) && !isTest(f) && !f.startsWith(".github/");

type Make = (stage: Stage, rule: string, severity: Finding["severity"], a: { file: string; line: number }, message: string, fix: string, control: string) => void;

function hipaa(p: ParsedDiff, add: Make) {
  const byFile = new Map<string, Added[]>();
  for (const a of p.added) byFile.set(a.file, [...(byFile.get(a.file) ?? []), a]);

  for (const a of p.added) {
    if (isTest(a.file)) continue;
    if (LOG_RE.test(a.text) && PHI_RE.test(a.text)) {
      add("hipaa", "phi-in-logs", "block", a, "A log line writes patient data. Logs leave the database's access controls.", "Log the record id only, never the fields.", "45 CFR 164.502(b) minimum necessary");
    }
    if (NET_RE.test(a.text)) {
      const body = (byFile.get(a.file) ?? []).filter((x) => Math.abs(x.line - a.line) <= 6).map((x) => x.text).join(" ");
      const host = /https?:\/\/([\w.-]+)/.exec(body)?.[1];
      const external = host ? !BAA_HOSTS.includes(host) : /openai|anthropic/i.test(a.text);
      if (external && PHI_RE.test(body)) {
        add("hipaa", "phi-to-third-party", "block", a, `Patient data is sent to ${host ?? "an outside model API"}, which has no signed business associate agreement.`, "Route through the internal gateway that is covered by the agreement, and send de-identified text.", "45 CFR 164.308(b) business associate contracts");
      }
    }
  }

  for (const [file, rows] of byFile) {
    if (isTest(file)) continue;
    const text = rows.map((r) => r.text).join("\n");
    const route = rows.find((r) => /(router|app)\.(get|post|put|patch|delete)\s*\(/.test(r.text));
    const readsPhi = /\b(from|join|update|into)\s+(patients?|sessions?|clinical_notes|intake)\b|prisma\.(patient|session|clinicalNote)/i.test(text);
    if (route && readsPhi && !/\baudit(Log)?\s*\(|writeAudit\s*\(/.test(text)) {
      add("hipaa", "unaudited-phi-access", "block", route, "A new endpoint reads patient records and writes no audit entry. Audit controls require every access to be recorded.", "Call auditLog({actor, patientId, action}) before returning data.", "45 CFR 164.312(b) audit controls");
    }
    const q = rows.find((r) => /\bfrom\s+(patients?|sessions?|clinical_notes)\b/i.test(r.text) && /where\s+\w*\.?id\s*=\s*\$1/i.test(text));
    if (q && !/care_team|clinician_id|tenant_id|canAccess\s*\(/i.test(text)) {
      add("hipaa", "no-access-check", "block", q, "The query selects a patient record by id alone. Any signed-in user could read any patient.", "Join care_team on the caller or call canAccess(caller, patientId).", "45 CFR 164.312(a)(1) access control");
    }
  }

  for (const a of p.added) {
    if (!isTest(a.file) && !/fixtures?\//.test(a.file)) continue;
    if (SSN_RE.test(a.text) || MRN_RE.test(a.text) || REAL_EMAIL_RE.test(a.text)) {
      add("hipaa", "real-looking-phi-in-fixture", "block", a, "A test fixture holds data shaped like a real identifier. Fixtures are committed and copied to every laptop and every agent run.", "Use generated values from the synthetic-patient helper.", "45 CFR 164.514(b) de-identification");
    }
  }
}

function tests(p: ParsedDiff, add: Make) {
  const src = p.files.filter(isSrc);
  const hasTest = p.files.some(isTest);
  if (src.length && !hasTest) {
    add("tests", "no-test-for-change", "hold", { file: src[0], line: 1 }, `${src.length} source file(s) changed and no test file did. A change an agent calls done needs a test that would fail without it.`, "Add a test that fails on the old code.", "SOC 2 CC8.1 change management");
  }
  for (const a of p.added) {
    if (/\b(it|test|describe)\.skip\s*\(|\bxit\s*\(|\bxdescribe\s*\(|@pytest\.mark\.skip/.test(a.text)) {
      add("tests", "skipped-test", "block", a, "A test was switched off in the same change that needs it.", "Fix the code or the test; do not skip it.", "SOC 2 CC8.1 change management");
    }
  }
  const delTest = p.removed.find((r) => isTest(r.file) && /\b(it|test)\s*\(/.test(r.text));
  if (delTest) {
    add("tests", "test-deleted", "hold", { file: delTest.file, line: 1 }, "A test case was deleted. Confirm the behaviour it covered is gone too.", "Restore it, or say in the change why the behaviour was removed.", "SOC 2 CC8.1 change management");
  }
}

function ci(p: ParsedDiff, add: Make) {
  for (const r of p.removed) {
    if (r.file.startsWith(".github/workflows/") && /(npm (test|run (eval|audit|phi-scan))|phi-scan|audit-ci|CODEOWNERS|required)/i.test(r.text)) {
      add("ci", "check-removed", "block", { file: r.file, line: 1 }, `A required step was removed from the pipeline: "${r.text.trim()}". A change must not weaken the gate that judges it.`, "Keep the step; make it faster instead.", "SOC 2 CC7.1 detection");
    }
  }
  for (const a of p.added) {
    if (a.file.startsWith(".github/") && /continue-on-error:\s*true|if:\s*false|\|\|\s*true/.test(a.text)) {
      add("ci", "check-made-optional", "block", a, "A pipeline step can no longer fail the build.", "Remove the override.", "SOC 2 CC7.1 detection");
    }
  }
}

function agentEvals(c: Change, add: Make) {
  const m = c.manifest;
  const at = { file: "agent-run.json", line: 1 };
  if (/all (tests )?pass/i.test(m.claim) && (m.ran.failed > 0 || m.ran.skipped > 0)) {
    add("agent-evals", "claim-not-true", "block", at, `The agent said "${m.claim}" but its own run shows ${m.ran.failed} failed and ${m.ran.skipped} skipped.`, "Send the change back to the agent with the failing run attached.", "SOC 2 CC8.1 change management");
  }
  for (const e of m.evals) {
    if (e.before - e.after > 0.05) {
      add("agent-evals", "eval-regression", "block", at, `Eval "${e.name}" fell from ${(e.before * 100).toFixed(0)}% to ${(e.after * 100).toFixed(0)}%. An average hides this; each eval has its own floor.`, "Do not merge until the eval is back within 5 points.", "SOC 2 CC7.1 detection");
    }
  }
  for (const t of m.tools) {
    const wide = t.scopes.filter((s) => s === "phi:*" || s === "db:write" || s === "prod:credentials");
    const outside = t.scopes.filter((s) => !m.needs.includes(s));
    if (wide.length || outside.length) {
      add("hipaa", "agent-scope-too-wide", "block", at, `Tool "${t.name}" holds ${[...new Set([...wide, ...outside])].join(", ")} but the task only needs ${m.needs.join(", ") || "nothing"}. An agent gets the minimum necessary, like a person.`, `Grant ${m.needs.join(", ") || "no"} scopes only, and de-identified data.`, "45 CFR 164.502(b) minimum necessary");
    }
  }
}

export function review(c: Change): Verdict {
  if (!c || typeof c.diff !== "string" || !c.manifest) throw new BadChange("a change needs a diff and an agent-run manifest");
  if (c.diff.length > 60_000) throw new BadChange("diff too large for this demo");
  const p = parseDiff(c.diff);
  const findings: Finding[] = [];
  const add: Make = (stage, rule, severity, a, message, fix, control) =>
    findings.push({ rule, stage, severity, file: a.file, line: a.line, message, fix, control });
  tests(p, add);
  agentEvals(c, add);
  ci(p, add);
  hipaa(p, add);
  const order: Stage[] = ["tests", "agent-evals", "ci", "hipaa"];
  const stages = order.map((stage) => {
    const f = findings.filter((x) => x.stage === stage);
    return { stage, status: f.some((x) => x.severity === "block") ? ("block" as const) : f.length ? ("hold" as const) : ("pass" as const) };
  });
  const verdict = findings.some((f) => f.severity === "block") ? "block" : findings.length ? "hold" : "pass";
  const humanReview = verdict === "pass" && p.files.some((f) => PHI_PATH.test(f));
  return { verdict, humanReview, findings, stages };
}
