import { pathToFileURL } from "node:url";
import { CORPUS } from "./corpus.ts";
import { buildModel } from "./model.ts";
import type { CodeModel } from "./model.ts";
import { runQuestion } from "./orchestrator.ts";

export interface GoldenPair {
  file: string;
  token: string;
}

export interface EvalQuestion {
  id: string;
  question: string;
  answerable: boolean;
  expected: GoldenPair[];
  expectedFiles: string[];
}

export const GOLDEN: EvalQuestion[] = [
  {
    id: "penalty-prior-auth",
    question: "Where is the out-of-network penalty calculated, and which rule decides whether prior authorization is required?",
    answerable: true,
    expected: [
      { file: "claims/AdjudicationEngine.java", token: "applynetworkpenalty" },
      { file: "rules/RuleTable.java", token: "priorauth" },
    ],
    expectedFiles: ["claims/AdjudicationEngine.java", "rules/RuleTable.java"],
  },
  {
    id: "eligibility-timeout",
    question: "What happens when the eligibility service times out?",
    answerable: true,
    expected: [
      { file: "eligibility/EligibilityClient.java", token: "eligibilitytimeoutexception" },
      { file: "eligibility/EligibilityClient.java", token: "unknown" },
    ],
    expectedFiles: ["eligibility/EligibilityClient.java", "ops/NightlyBatch.java"],
  },
  {
    id: "lookup-99213",
    question: "Is procedure 99213 covered, and what is its fee?",
    answerable: true,
    expected: [
      { file: "rules/RuleTable.java", token: "99213" },
      { file: "claims/FeeSchedule.java", token: "99213" },
    ],
    expectedFiles: ["rules/RuleTable.java", "claims/FeeSchedule.java"],
  },
  {
    id: "lookup-j1100",
    question: "Does procedure J1100 require prior authorization, and what is its fee?",
    answerable: true,
    expected: [
      { file: "rules/RuleTable.java", token: "j1100" },
      { file: "claims/FeeSchedule.java", token: "j1100" },
    ],
    expectedFiles: ["rules/RuleTable.java", "claims/FeeSchedule.java", "claims/AdjudicationEngine.java"],
  },
  {
    id: "impact-deductible-reset",
    question: "If we change how the deductible resets at the policy year boundary, what else is affected?",
    answerable: true,
    expected: [
      { file: "claims/DeductibleLedger.java", token: "resetdeductible" },
      { file: "ops/PolicyYearRollover.java", token: "resetdeductible" },
    ],
    expectedFiles: ["claims/DeductibleLedger.java", "ops/PolicyYearRollover.java", "claims/AdjudicationEngine.java", "ops/NightlyBatch.java"],
  },
  {
    id: "unsupported-refund",
    question: "What is the refund policy for cancelled gym memberships?",
    answerable: false,
    expected: [],
    expectedFiles: [],
  },
];

export interface EvalRow {
  id: string;
  question: string;
  answerable: boolean;
  pattern: string;
  status: string;
  claims: number;
  verified: number;
  rejected: number;
  citationsOk: number;
  citationsTotal: number;
  goldenMatched: number;
  goldenTotal: number;
  recall: number | null;
  precision: number | null;
  grounded: number | null;
  refusalOk: boolean | null;
  pass: boolean;
}

export interface GateCheck {
  metric: string;
  measured: number;
  floor: number;
  pass: boolean;
}

export interface EvalReport {
  rows: EvalRow[];
  summary: {
    questions: number;
    answerable: number;
    groundedness: number;
    traceability: number;
    evidenceRecall: number;
    precision: number;
    refusal: number;
  };
  floors: { groundedness: number; traceability: number; evidenceRecall: number; precision: number; refusal: number };
  gate: { pass: boolean; checks: GateCheck[] };
  degraded: string | null;
}

export const FLOORS = { groundedness: 1.0, traceability: 1.0, evidenceRecall: 0.85, precision: 0.6, refusal: 1.0 };

export async function runEval(opts: { model?: CodeModel; degraded?: string | null } = {}): Promise<EvalReport> {
  const degraded = opts.degraded ?? null;
  const model = opts.model ?? (degraded === "stale-index" ? buildModel(CORPUS, 3) : buildModel());
  const rows: EvalRow[] = [];
  let sumGrounded = 0;
  let sumClaims = 0;
  let sumVerifiedAnswerable = 0;
  let citationsOkAll = 0;
  let citationsTotalAll = 0;
  let recallSum = 0;
  let recallCount = 0;
  let precisionSum = 0;
  let precisionCount = 0;
  let refusalOk = 0;
  let refusalTotal = 0;
  let traceOkAll = 0;
  let traceTotalAll = 0;

  for (const g of GOLDEN) {
    const run = await runQuestion(g.question, { model, narrate: false });
    const okCites = run.citations.length;
    // run.citations only lists verified citations; traceability is measured over all candidate claims.
    const allCites = run.claims.reduce((n, c) => n + c.citations.length, 0);
    traceOkAll += okCites;
    traceTotalAll += allCites;
    const verifiedCitations = run.citations;
    let goldenMatched = 0;
    for (const p of g.expected) {
      const hit = verifiedCitations.some((c) => c.file === p.file && c.code.toLowerCase().includes(p.token.toLowerCase()));
      if (hit) goldenMatched++;
    }
    const recall = g.expected.length > 0 ? goldenMatched / g.expected.length : null;
    const precision =
      g.answerable && verifiedCitations.length > 0
        ? verifiedCitations.filter((c) => g.expectedFiles.includes(c.file)).length / verifiedCitations.length
        : g.answerable
          ? 0
          : null;
    const grounded = g.answerable
      ? run.claims.length > 0
        ? run.verified.length / run.claims.length
        : 0
      : run.claims.length === 0
        ? 1
        : run.verified.length / run.claims.length;
    const refusal =
      !g.answerable ? run.answer.status === "insufficient_evidence" && run.verified.length === 0 : null;

    if (g.answerable) {
      sumGrounded += run.verified.length;
      sumClaims += run.claims.length;
      sumVerifiedAnswerable += run.verified.length;
      if (recall !== null) {
        recallSum += recall;
        recallCount++;
      }
      if (precision !== null) {
        precisionSum += precision;
        precisionCount++;
      }
      citationsOkAll += verifiedCitations.length;
      citationsTotalAll += allCites;
    } else {
      refusalTotal++;
      if (refusal) refusalOk++;
    }
    const pass =
      g.answerable
        ? run.answer.status === "grounded" && run.verified.length > 0 && run.rejected.length === 0 && (recall ?? 0) === 1
        : refusal === true;
    rows.push({
      id: g.id,
      question: g.question,
      answerable: g.answerable,
      pattern: run.pattern.id,
      status: run.answer.status,
      claims: run.claims.length,
      verified: run.verified.length,
      rejected: run.rejected.length,
      citationsOk: okCites,
      citationsTotal: allCites,
      goldenMatched,
      goldenTotal: g.expected.length,
      recall,
      precision,
      grounded,
      refusalOk: refusal,
      pass,
    });
  }

  const groundedness = sumClaims > 0 ? sumGrounded / sumClaims : 0;
  const traceability = traceTotalAll > 0 ? traceOkAll / traceTotalAll : 1;
  const evidenceRecall = recallCount > 0 ? recallSum / recallCount : 0;
  const precision = precisionCount > 0 ? precisionSum / precisionCount : 0;
  const refusal = refusalTotal > 0 ? refusalOk / refusalTotal : 1;

  const checks: GateCheck[] = [
    { metric: "groundedness", measured: Number(groundedness.toFixed(3)), floor: FLOORS.groundedness, pass: groundedness >= FLOORS.groundedness },
    { metric: "traceability", measured: Number(traceability.toFixed(3)), floor: FLOORS.traceability, pass: traceability >= FLOORS.traceability },
    { metric: "evidence-recall", measured: Number(evidenceRecall.toFixed(3)), floor: FLOORS.evidenceRecall, pass: evidenceRecall >= FLOORS.evidenceRecall },
    { metric: "citation-precision", measured: Number(precision.toFixed(3)), floor: FLOORS.precision, pass: precision >= FLOORS.precision },
    { metric: "refusal", measured: Number(refusal.toFixed(3)), floor: FLOORS.refusal, pass: refusal >= FLOORS.refusal },
  ];

  return {
    rows,
    summary: {
      questions: GOLDEN.length,
      answerable: GOLDEN.filter((g) => g.answerable).length,
      groundedness: Number(groundedness.toFixed(3)),
      traceability: Number(traceability.toFixed(3)),
      evidenceRecall: Number(evidenceRecall.toFixed(3)),
      precision: Number(precision.toFixed(3)),
      refusal: Number(refusal.toFixed(3)),
    },
    floors: FLOORS,
    gate: { pass: checks.every((c) => c.pass), checks },
    degraded,
  };
}

async function main(): Promise<void> {
  const degraded = process.argv.includes("--degraded") ? "stale-index" : null;
  const report = await runEval({ degraded });
  console.log(`Offline eval (${report.rows.length} questions${degraded ? ", degraded: stale-index" : ""})`);
  console.log("id                      pattern                  status                  claims  golden  recall  precision  pass");
  for (const r of report.rows) {
    console.log(
      [
        r.id.padEnd(23),
        r.pattern.padEnd(24),
        r.status.padEnd(23),
        String(r.claims).padEnd(7),
        `${r.goldenMatched}/${r.goldenTotal}`.padEnd(8),
        (r.recall === null ? "-" : r.recall.toFixed(2)).padEnd(8),
        (r.precision === null ? "-" : r.precision.toFixed(2)).padEnd(11),
        r.pass ? "yes" : "NO",
      ].join(" "),
    );
  }
  for (const c of report.gate.checks) {
    console.log(`${c.pass ? "PASS" : "FAIL"} ${c.metric}: ${c.measured} (floor ${c.floor})`);
  }
  console.log(`Regression gate: ${report.gate.pass ? "PASS" : "FAIL"}`);
  process.exitCode = report.gate.pass ? 0 : 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  await main();
}
