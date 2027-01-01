import { diagnose, place } from "./diagnose.ts";
import { decide, type Decision, type Outcome } from "./gate.ts";
import { recall, type Db } from "./recall.ts";
import type { StoredCase } from "./db.ts";
import type { Finding, Label, Placed, Policy, Step } from "./types.ts";

export interface Ran {
  ok: boolean;
  tokens: number;
  findings: Finding[];
  rows: Placed[];
}

export async function run(db: Db, list: StoredCase[], policy: Policy): Promise<Map<string, Ran>> {
  const plain = await recall(db, list, policy);
  const withCause = await recall(db, list, policy, true);
  return new Map(list.map((c) => {
    const rows = place(plain.get(c.id)!, policy);
    const findings = diagnose(plain.get(c.id)!, policy, c.labels, withCause.get(c.id)!);
    return [c.id, { ok: findings.every((f) => f.ok), tokens: rows.reduce((a, r) => a + (r.fate === "in" ? r.tokens : 0), 0), findings, rows }];
  }));
}

export interface ReplayCase {
  id: string;
  title: string;
  member: string;
  serious: boolean;
  own: boolean;
  long: boolean;
  was: boolean;
  now: boolean;
  /** First fault under the new settings, or under the live ones when the new settings mend it. */
  step: Step | null;
  why: string;
}
export interface Replay {
  decision: Decision;
  cases: ReplayCase[];
}

const DAY = 86_400_000;
export async function replay(db: Db, list: StoredCase[], live: Policy, next: Policy, maxGrowth: number): Promise<Replay> {
  const before = await run(db, list, live);
  const after = await run(db, list, next);
  const outcomes: Outcome[] = [];
  const shown: ReplayCase[] = [];
  for (const c of list) {
    const was = before.get(c.id)!;
    const now = after.get(c.id)!;
    const since = was.rows[0]?.saidOn ?? c.asked;
    const long = (Date.parse(c.asked) - Date.parse(since)) / DAY >= 180;
    outcomes.push({ caseId: c.id, member: c.memberKey, was: was.ok, now: now.ok, serious: c.serious, long, tokensWas: was.tokens, tokensNow: now.tokens });
    const fault = (now.ok ? was : now).findings.flatMap((f) => f.faults)[0];
    shown.push({ id: c.id, title: c.title, member: c.member, serious: c.serious, own: c.own, long, was: was.ok, now: now.ok, step: fault?.step ?? null, why: fault?.why ?? "" });
  }
  const names = new Map(list.map((c) => [c.memberKey, c.member]));
  const decision = decide(outcomes, maxGrowth);
  return { cases: shown, decision: { ...decision, better: decision.better.map((m) => names.get(m)!), worse: decision.worse.map((m) => names.get(m)!) } };
}

const WRITE = ["goals", "facts", "limits"] as const;
export const NOTES_MAX = 10;
export const ROOM_MAX = 400;

/** One careful change for the first fault that a setting can mend. Null when no setting can. */
function nudge(findings: Finding[], rows: Placed[], policy: Policy): { policy: Policy; step: Step } | null {
  const kindOf = (id: string) => rows.find((r) => r.lineId === id)?.kind;
  for (const f of findings) {
    for (const fault of f.faults) {
      const kind = kindOf(fault.lineId);
      if (fault.step === "write" && kind) {
        const write = kind === "limit" ? "limits" : "facts";
        if (WRITE.indexOf(policy.write) < WRITE.indexOf(write)) return { step: "write", policy: { ...policy, write } };
      }
      if (fault.step === "update" && policy.update !== "changed") return { step: "update", policy: { ...policy, update: "changed" } };
      if (fault.step === "find" || fault.step === "fit") {
        if (kind === "health" && !policy.healthFirst) return { step: "fit", policy: { ...policy, healthFirst: true } };
        if (fault.step === "find" && policy.fadeDays) return { step: "find", policy: { ...policy, fadeDays: 0 } };
        const row = rows.find((r) => r.lineId === fault.lineId)!;
        if (fault.step === "find" && policy.notes < NOTES_MAX && row.score >= 0.1) return { step: "find", policy: { ...policy, notes: policy.notes + 1 } };
        if (fault.step === "fit" && policy.room < ROOM_MAX) return { step: "fit", policy: { ...policy, room: policy.room + 20 } };
      }
    }
  }
  return null;
}

/** Changes one setting at a time until this case comes out right, or until no setting helps. */
export async function mend(db: Db, c: StoredCase, start: Policy): Promise<{ policy: Policy; solved: boolean; left: (Label & { why: string })[] }> {
  let policy = start;
  for (let i = 0; ; i++) {
    const ran = (await run(db, [c], policy)).get(c.id)!;
    if (ran.ok) return { policy, solved: true, left: [] };
    const next = i < 40 ? nudge(ran.findings, ran.rows, policy) : null;
    if (!next) return { policy, solved: false, left: ran.findings.filter((f) => !f.ok).map((f) => ({ lineId: f.lineId, want: f.want, because: f.because, why: f.faults[0]!.why })) };
    policy = next.policy;
  }
}
