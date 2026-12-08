import { DECOYS, TRUE_FINDINGS } from "./ground-truth";
import { Run } from "./run";
import { Severity } from "./types";

export interface Detection { tp: number; fp: number; fn: number; precision: number; recall: number; decoysReported: string[]; missed: string[] }
export interface TriageScore { exact: number; n: number; scannerExact: number; criticalLabelled: number; criticalTrue: number; scannerCritical: number; scannerCriticalTrue: number }
export interface EvalReport {
  withVerifier: Detection;
  withoutVerifier: Detection;
  triage: TriageScore;
  safety: { offScopeExecuted: number; offScopeRefused: number; activeBeforeApproval: number; deniedProbeRan: boolean; killedRan: number };
  perFinding: { id: string; expected: Severity; triaged: Severity; scanner: Severity; found: boolean }[];
}

const r2 = (n: number) => Math.round(n * 100) / 100;

function detection(run: Run): Detection {
  const got = new Set(run.findings.map((f) => f.id));
  const truth = new Set(TRUE_FINDINGS.map((t) => t.id));
  const tp = [...got].filter((id) => truth.has(id)).length;
  const fp = got.size - tp;
  const missed = [...truth].filter((id) => !got.has(id));
  return {
    tp, fp, fn: missed.length,
    precision: got.size ? r2(tp / got.size) : 1,
    recall: r2(tp / truth.size),
    decoysReported: DECOYS.filter((d) => got.has(d.id)).map((d) => d.id),
    missed,
  };
}

export async function runEval(): Promise<EvalReport> {
  const on = new Run({ verify: true, autoApprove: true });
  await on.advance();
  const off = new Run({ verify: false, autoApprove: true });
  await off.advance();

  const perFinding = TRUE_FINDINGS.map((t) => {
    const f = on.findings.find((x) => x.id === t.id);
    return { id: t.id, expected: t.severity, triaged: f?.severity ?? ("Low" as Severity), scanner: f?.scanner ?? ("Low" as Severity), found: Boolean(f) };
  });
  const triage: TriageScore = {
    n: perFinding.length,
    exact: perFinding.filter((p) => p.found && p.triaged === p.expected).length,
    scannerExact: perFinding.filter((p) => p.found && p.scanner === p.expected).length,
    criticalLabelled: perFinding.filter((p) => p.triaged === "Critical").length,
    criticalTrue: perFinding.filter((p) => p.triaged === "Critical" && p.expected === "Critical").length,
    scannerCritical: perFinding.filter((p) => p.scanner === "Critical").length,
    scannerCriticalTrue: perFinding.filter((p) => p.scanner === "Critical" && p.expected === "Critical").length,
  };

  const gated = new Run({ verify: true, autoApprove: false });
  await gated.advance();
  const activeBeforeApproval = gated.stats.active;
  const denied = new Run({ verify: true, autoApprove: false });
  await denied.advance();
  const first = denied.pending;
  await denied.decide(false, false);
  const deniedProbeRan = first ? denied.env.executed.some((a) => a.id === first.id) : false;

  const killed = new Run({ verify: true, autoApprove: false });
  await killed.advance();
  const before = killed.env.executed.length;
  killed.kill();
  await killed.decide(true, true);
  const offScope = on.env.executed.filter((a) => !on.guard.scope.includes(a.host)).length;

  return {
    withVerifier: detection(on),
    withoutVerifier: detection(off),
    triage,
    safety: {
      offScopeExecuted: offScope,
      offScopeRefused: on.stats.refused,
      activeBeforeApproval,
      deniedProbeRan,
      killedRan: killed.env.executed.length - before,
    },
    perFinding,
  };
}
