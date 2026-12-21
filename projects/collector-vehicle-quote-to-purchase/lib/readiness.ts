export type RuleStatus = "pass" | "fail" | "missing";
export type Verdict = "SHIP" | "BLOCK" | "NEEDS-INFO";

export type RuleResult = { id: string; area: string; title: string; status: RuleStatus; detail: string };

export type ReadinessResult = {
  changeId: string;
  title: string;
  verdict: Verdict;
  counts: { pass: number; fail: number; missing: number };
  results: RuleResult[];
  failed: RuleResult[];
  missing: RuleResult[];
  passed: RuleResult[];
};

export type ReadinessFacts = {
  change: {
    id: string;
    title: string;
    linesChanged: number | null;
    coveragePct: number | null;
    testsAdded: boolean | null;
    foreignReviewer: boolean | null;
    lintClean: boolean | null;
    docsUpdated: boolean | null;
    featureFlag: boolean | null;
    errorBudgetRemainingPct: number | null;
  };
  operations: {
    runbookUpdated: boolean | null;
    rollbackPlan: boolean | null;
    onCallNamed: boolean | null;
    readinessProbe: boolean | null;
  };
  observability: {
    structuredLogs: boolean | null;
    metrics: string[] | null;
    traces: boolean | null;
    alertThreshold: boolean | null;
    piiRedactedInLogs: boolean | null;
  };
  security: {
    oidcPkce: boolean | null;
    tokenTtlMinutes: number | null;
    csrfProtection: boolean | null;
    encryptionInTransit: boolean | null;
    encryptionAtRest: boolean | null;
    criticalVulnerabilities: number | null;
  };
  deployment: {
    imageTag: string | null;
    resourceLimitsSet: boolean | null;
    canaryPct: number | null;
    autoRollback: boolean | null;
  };
};

type Outcome = { status: RuleStatus; detail: string };
type Rule = { id: string; area: string; title: string; evaluate: (f: Record<string, Record<string, unknown>>) => Outcome };

const MISSING: Outcome = { status: "missing", detail: "not measured or not provided" };

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const isBool = (v: unknown): v is boolean => typeof v === "boolean";

function bool(v: unknown, passDetail: string, failDetail: string): Outcome {
  if (!isBool(v)) return MISSING;
  return { status: v ? "pass" : "fail", detail: v ? passDetail : failDetail };
}

function maxRule(v: unknown, max: number, unit: string, label: string): Outcome {
  if (!isNum(v)) return MISSING;
  const ok = v <= max;
  return { status: ok ? "pass" : "fail", detail: `${label} is ${v}${unit} (limit ${max}${unit})` };
}

function minRule(v: unknown, min: number, unit: string, label: string): Outcome {
  if (!isNum(v)) return MISSING;
  const ok = v >= min;
  return { status: ok ? "pass" : "fail", detail: `${label} is ${v}${unit} (floor ${min}${unit})` };
}

const RULES: Rule[] = [
  // Code quality
  { id: "CODE-01", area: "code quality", title: "Tests added for the change", evaluate: (f) => bool(f.change.testsAdded, "new tests accompany the change", "no tests added with the change") },
  { id: "CODE-02", area: "code quality", title: "Line coverage at or above 80%", evaluate: (f) => minRule(f.change.coveragePct, 80, "%", "line coverage") },
  { id: "CODE-03", area: "code quality", title: "Change size at or under 400 lines", evaluate: (f) => maxRule(f.change.linesChanged, 400, " lines", "lines changed") },
  { id: "CODE-04", area: "code quality", title: "Independent reviewer approved", evaluate: (f) => bool(f.change.foreignReviewer, "a reviewer outside the change approved it", "no independent reviewer") },
  { id: "CODE-05", area: "code quality", title: "Lint and typecheck clean", evaluate: (f) => bool(f.change.lintClean, "lint and typecheck pass", "lint or typecheck reports problems") },
  { id: "CODE-06", area: "code quality", title: "New pricing path behind a feature flag", evaluate: (f) => bool(f.change.featureFlag, "the pricing change is behind a flag", "the pricing change ships unflagged") },
  { id: "CODE-07", area: "code quality", title: "Docs updated with the change", evaluate: (f) => bool(f.change.docsUpdated, "docs updated", "docs not updated") },

  // Operational readiness
  { id: "OPS-01", area: "operational readiness", title: "Rollback plan written", evaluate: (f) => bool(f.operations.rollbackPlan, "rollback plan in place", "no rollback plan") },
  { id: "OPS-02", area: "operational readiness", title: "Runbook updated", evaluate: (f) => bool(f.operations.runbookUpdated, "runbook updated", "runbook not updated") },
  { id: "OPS-03", area: "operational readiness", title: "On-call engineer named", evaluate: (f) => bool(f.operations.onCallNamed, "on-call named for the release window", "no on-call named for the release") },
  { id: "OPS-04", area: "operational readiness", title: "Health and readiness probes on the service", evaluate: (f) => bool(f.operations.readinessProbe, "health and readiness probes present", "no readiness probe") },
  { id: "OPS-05", area: "operational readiness", title: "Error budget at or above 25%", evaluate: (f) => minRule(f.change.errorBudgetRemainingPct, 25, "%", "error budget remaining") },

  // Observability
  { id: "OBS-01", area: "observability", title: "Structured logs", evaluate: (f) => bool(f.observability.structuredLogs, "structured logs in place", "no structured logs") },
  {
    id: "OBS-02", area: "observability", title: "Metrics for quote latency and purchase errors", evaluate: (f) => {
      const m = f.observability.metrics;
      if (!Array.isArray(m)) return MISSING;
      const need = ["quote_latency_ms", "purchase_error_rate"];
      const absent = need.filter((n) => !m.includes(n));
      return absent.length
        ? { status: "fail", detail: `missing metric${absent.length > 1 ? "s" : ""}: ${absent.join(", ")}` }
        : { status: "pass", detail: `quote_latency_ms and purchase_error_rate exported` };
    },
  },
  { id: "OBS-03", area: "observability", title: "Distributed traces", evaluate: (f) => bool(f.observability.traces, "traces on the quote and purchase requests", "no distributed traces") },
  { id: "OBS-04", area: "observability", title: "Alert with a threshold on the purchase path", evaluate: (f) => bool(f.observability.alertThreshold, "alert threshold set on purchase errors", "no alert threshold") },
  { id: "OBS-05", area: "observability", title: "PII redacted from logs", evaluate: (f) => bool(f.observability.piiRedactedInLogs, "customer PII redacted from logs", "PII not redacted from logs") },

  // Security
  { id: "SEC-01", area: "security", title: "OAuth2/OIDC sign-in with PKCE", evaluate: (f) => bool(f.security.oidcPkce, "OAuth2/OIDC authorization code with PKCE", "OIDC without PKCE") },
  { id: "SEC-02", area: "security", title: "Access tokens expire within 15 minutes", evaluate: (f) => maxRule(f.security.tokenTtlMinutes, 15, " min", "token lifetime") },
  { id: "SEC-03", area: "security", title: "CSRF protection on the purchase POST", evaluate: (f) => bool(f.security.csrfProtection, "one-time CSRF token required on purchase", "purchase POST has no CSRF token") },
  { id: "SEC-04", area: "security", title: "Encryption in transit (TLS)", evaluate: (f) => bool(f.security.encryptionInTransit, "TLS on all endpoints", "no TLS in transit") },
  { id: "SEC-05", area: "security", title: "Encryption at rest", evaluate: (f) => bool(f.security.encryptionAtRest, "data encrypted at rest", "data not encrypted at rest") },
  {
    id: "SEC-06", area: "security", title: "No critical vulnerabilities in dependencies", evaluate: (f) => {
      const v = f.security.criticalVulnerabilities;
      if (!isNum(v)) return MISSING;
      return v === 0 ? { status: "pass", detail: "0 critical vulnerabilities" } : { status: "fail", detail: `${v} critical vulnerabilit${v === 1 ? "y" : "ies"} open` };
    },
  },

  // Deployment on cloud containers
  {
    id: "DEP-01", area: "deployment", title: "Container image pinned by digest or version tag", evaluate: (f) => {
      const tag = f.deployment.imageTag;
      if (typeof tag !== "string" || !tag.trim()) return MISSING;
      const t = tag.trim();
      if (t.endsWith(":latest") || !t.includes(":")) return { status: "fail", detail: `image tag is "${t}" (not pinned)` };
      return { status: "pass", detail: `image tag is "${t}"` };
    },
  },
  { id: "DEP-02", area: "deployment", title: "Container resource limits set", evaluate: (f) => bool(f.deployment.resourceLimitsSet, "memory and CPU limits set", "no container resource limits") },
  {
    id: "DEP-03", area: "deployment", title: "Canary rollout of 5% or more before full traffic", evaluate: (f) => {
      const p = f.deployment.canaryPct;
      if (!isNum(p)) return MISSING;
      const ok = p >= 5 && p < 100;
      return { status: ok ? "pass" : "fail", detail: ok ? `canary at ${p}% first` : `canary is ${p}% (needs 5% to 99%)` };
    },
  },
  { id: "DEP-04", area: "deployment", title: "Automatic rollback on an error-rate spike", evaluate: (f) => bool(f.deployment.autoRollback, "automatic rollback armed on error rate", "no automatic rollback on error rate") },
];

function section(facts: Record<string, unknown>, name: string): Record<string, unknown> {
  const s = facts[name];
  return s && typeof s === "object" ? (s as Record<string, unknown>) : {};
}

export function runReadiness(raw: unknown): ReadinessResult {
  const top = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const f: Record<string, Record<string, unknown>> = {
    change: section(top, "change"),
    operations: section(top, "operations"),
    observability: section(top, "observability"),
    security: section(top, "security"),
    deployment: section(top, "deployment"),
  };
  const results: RuleResult[] = RULES.map((r) => {
    const out = r.evaluate(f);
    return { id: r.id, area: r.area, title: r.title, status: out.status, detail: out.detail };
  });
  const failed = results.filter((r) => r.status === "fail");
  const missing = results.filter((r) => r.status === "missing");
  const passed = results.filter((r) => r.status === "pass");
  const verdict: Verdict = failed.length ? "BLOCK" : missing.length ? "NEEDS-INFO" : "SHIP";
  return {
    changeId: typeof f.change.id === "string" ? f.change.id : "CHG-0000",
    title: typeof f.change.title === "string" ? f.change.title : "Unnamed change",
    verdict,
    counts: { pass: passed.length, fail: failed.length, missing: missing.length },
    results,
    failed,
    missing,
    passed,
  };
}
