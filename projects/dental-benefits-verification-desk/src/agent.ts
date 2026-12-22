import { guard, toBreakdown, type Breakdown } from "./breakdown.js";
import { ClearinghouseError, send270 } from "./clearinghouse.js";
import type { Db, Row, Sql } from "./db.js";
import { decide, readRestrictions, type ModelDeps } from "./model.js";
import { Conflict, writeBenefits } from "./pms.js";
import { scenario } from "./scenarios.js";
import { build270, parse271 } from "./x12.js";

export const MAX_ATTEMPTS = 3;
export const backoffMs = (attempt: number) => 1000 * 2 ** (attempt - 1);

export const log = (db: Sql, id: number, kind: string, detail: string, tool: string | null = null, by: string | null = null) =>
  db.query("INSERT INTO event (verification_id, kind, tool, detail, chosen_by) VALUES ($1,$2,$3,$4,$5)", [id, kind, tool, detail, by]);

export type Outcome = { id: number; status: "verified" | "review" | "retry" | "skipped"; retryInMs?: number };

/** One pass of the agent over one verification. Safe to run twice: a row is claimed when queued, or when its worker has been silent for two minutes. */
export async function runVerification(db: Db, id: number, deps: ModelDeps = {}, now = Date.now()): Promise<Outcome> {
  const [row] = await db.query("UPDATE verification SET status='running', attempts=attempts+1, updated_at=now() WHERE id=$1 AND run_after<=$2 AND (status='queued' OR (status='running' AND updated_at < now() - interval '2 minutes')) RETURNING *", [id, now]);
  if (!row) return { id, status: "skipped" };
  const s = scenario(row.scenario)!;
  const { patient, payer, procedure } = s;
  await log(db, id, "tool", `${procedure.cdt} ${procedure.label} for ${patient.pmsId} with ${payer.name}`, "read_appointment", "rules");

  const request = build270({ trace: row.idem, payerId: payer.id, payerName: payer.name, npi: "1999999999", serviceDate: new Date(now).toISOString().slice(0, 10), ...patient });
  let response: string;
  try {
    response = send270(s, request, row.attempts, row.round);
  } catch (e) {
    if (!(e instanceof ClearinghouseError)) throw e;
    await log(db, id, "error", `Attempt ${row.attempts}: ${e.message}`, "send_270", "rules");
    if (e.retryable && row.attempts < MAX_ATTEMPTS) {
      const wait = backoffMs(row.attempts);
      await db.query("UPDATE verification SET status='queued', run_after=$2, request270=$3 WHERE id=$1", [id, now + wait, request]);
      return { id, status: "retry", retryInMs: wait };
    }
    return escalate(db, row, request, null, null, [{ rule: "payer-unreachable", detail: `${e.message} after ${row.attempts} attempts`, source: "payer data" }], []);
  }
  await log(db, id, "tool", `270 sent, 271 received (attempt ${row.attempts})`, "send_270", "rules");

  const parsed = parse271(response);
  if (parsed.rejections.length) {
    const code = parsed.rejections[0]!.value;
    return escalate(db, row, request, response, null, [{ rule: "payer-rejected", detail: `Payer rejected the inquiry (AAA ${code}${code === "72" ? ", invalid member ID" : ""})`, source: "needs a person" }], []);
  }
  const draft: Breakdown = toBreakdown(parsed);
  if (row.fault_injection && draft.preventivePct !== null) {
    // The classic misread: taking the patient's share for the plan's share.
    for (const f of ["preventivePct", "basicPct", "majorPct"] as const) if (draft[f] !== null) draft[f] = 100 - draft[f];
    await log(db, id, "warn", "Fault injection on: coinsurance read backwards in the draft", "parse_271", "test switch");
  } else {
    await log(db, id, "tool", "Mapped EB, HSD and MSG segments to a benefit breakdown", "parse_271", "rules");
  }

  const read = await readRestrictions(parsed.messages.map((m) => m.value), deps);
  await log(db, id, "tool", `${read.restrictions.filter((r) => r.kind !== "other").length} restriction(s) in payer notes${read.rejected.length ? `; ${read.rejected.length} unquoted model claim(s) discarded` : ""}`, "read_payer_notes", read.by);

  const problems = guard(draft, parsed, procedure.category);
  const blocking = read.restrictions.filter((r) => r.affects.includes(procedure.category));
  await log(db, id, problems.length ? "warn" : "tool", problems.length ? problems.map((p) => p.detail).join("; ") : "Every value matches its 271 segment and the totals are consistent", "check_draft", "guardrail");

  const decision = await decide(problems, blocking, deps);
  await log(db, id, "decision", decision.reason, decision.tool, decision.by);
  if (decision.tool === "escalate_to_person") {
    const extra = problems.length || blocking.length
      ? [...problems, ...blocking.map((r) => ({ rule: r.kind, detail: r.quote, source: "needs a person" as const }))]
      : [{ rule: "planner-asked", detail: decision.reason, source: "needs a person" as const }];
    return escalate(db, row, request, response, draft, extra, read.restrictions);
  }
  try {
    await db.tx(async (q) => {
      await writeBenefits(q, patient.pmsId, draft, id, "agent", null);
      await q.query("UPDATE verification SET status='verified', request270=$2, response271=$3, breakdown=$4::text::jsonb, problems='[]', restrictions=$5::text::jsonb, updated_at=now() WHERE id=$1",
        [id, request, response, JSON.stringify(draft), JSON.stringify(read.restrictions)]);
    });
  } catch (e) {
    if (!(e instanceof Conflict)) throw e;
    return escalate(db, row, request, response, draft, [{ rule: "stale-write", detail: e.message, source: "needs a person" }], read.restrictions);
  }
  await log(db, id, "done", `Benefits written to the practice record ${patient.pmsId}`, "write_to_pms", "agent");
  return { id, status: "verified" };
}

async function escalate(db: Db, row: Row, request: string, response: string | null, draft: Breakdown | null, problems: object[], restrictions: object[]): Promise<Outcome> {
  await db.query("UPDATE verification SET status='review', request270=$2, response271=$3, breakdown=$4::text::jsonb, problems=$5::text::jsonb, restrictions=$6::text::jsonb, updated_at=now() WHERE id=$1",
    [row.id, request, response, draft && JSON.stringify(draft), JSON.stringify(problems), JSON.stringify(restrictions)]);
  await log(db, row.id, "review", "Handed to a person; nothing written to the practice system", "escalate_to_person", "agent");
  return { id: row.id, status: "review" };
}
