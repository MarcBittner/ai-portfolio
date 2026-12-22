import { randomUUID } from "node:crypto";
import { log } from "./agent.js";
import { FIELDS, toBreakdown, type Breakdown } from "./breakdown.js";
import type { Row, Db } from "./db.js";
import { Conflict, writeBenefits } from "./pms.js";
import type { Queue } from "./queue.js";
import { scenario } from "./scenarios.js";
import { parse271 } from "./x12.js";

export class BadRequest extends Error {}

export async function start(db: Db, queue: Queue, scenarioId: string, faultInjection = false) {
  const s = scenario(scenarioId);
  if (!s) throw new BadRequest("Unknown scenario");
  const [row] = await db.query("INSERT INTO verification (scenario, idem, status, fault_injection) VALUES ($1,$2,'queued',$3) RETURNING id", [s.id, randomUUID().slice(0, 12), faultInjection]);
  await log(db, row!.id, "queued", `Verification requested for ${s.procedure.cdt}`);
  await queue.publish(row!.id);
  return row!.id as number;
}

export async function list(db: Db) {
  const rows = await db.query("SELECT * FROM verification ORDER BY id DESC LIMIT 20");
  const events = await db.query("SELECT * FROM event WHERE verification_id IN (SELECT id FROM verification ORDER BY id DESC LIMIT 20) ORDER BY id");
  const pms = await db.query("SELECT * FROM pms_benefits ORDER BY verification_id DESC");
  return { verifications: rows.map((r): Row => ({ ...r, events: events.filter((e) => e.verification_id === r.id) })), pms };
}

export async function resend(db: Db, queue: Queue, id: number) {
  const [row] = await db.query("UPDATE verification SET status='queued', attempts=0, run_after=0, round=round+1, fault_injection=false WHERE id=$1 AND status='review' RETURNING id", [id]);
  if (!row) throw new Conflict("This item is no longer waiting for a person");
  await log(db, id, "person", "Resend requested");
  await queue.publish(id);
}

/** A person finishes what automation could not. The write and the status change land together or not at all. */
export async function resolve(db: Db, id: number, input: { values?: Partial<Breakdown>; note?: string }) {
  const note = input.note?.trim().slice(0, 300);
  if (!note) throw new BadRequest("A note is required: how was this confirmed?");
  await db.tx(async (q) => {
    const [row] = await q.query("UPDATE verification SET status='resolved', updated_at=now() WHERE id=$1 AND status='review' RETURNING *", [id]);
    if (!row) throw new Conflict("This item is no longer waiting for a person");
    if (!row.breakdown) throw new BadRequest("No benefit values yet; resend it or fix the member ID first");
    if ((row.problems as { rule: string }[]).some((p) => p.rule === "grounded-in-271")) throw new BadRequest("The draft contradicts the 271; send it again instead of confirming it");
    const values: Breakdown = { ...(row.breakdown as Breakdown) };
    for (const f of FIELDS) {
      const v = input.values?.[f];
      if (v === undefined || f === "active") continue;
      if (v !== null && (typeof v !== "number" || !Number.isFinite(v) || v < 0)) throw new BadRequest(`${f} must be a positive number`);
      values[f] = v as never;
    }
    await writeBenefits(q, scenario(row.scenario)!.patient.pmsId, values, id, "person", note);
    await q.query("UPDATE verification SET breakdown=$2::text::jsonb WHERE id=$1", [id, JSON.stringify(values)]);
    await log(q, id, "person", `Confirmed and written: ${note}`, "write_to_pms", "person");
  });
}

/** Re-runs today's mapper over the stored 271: tells a bad payer answer apart from a bug of ours. */
export async function replay(db: Db, id: number) {
  const [row] = await db.query("SELECT * FROM verification WHERE id=$1", [id]);
  if (!row?.response271) throw new BadRequest("No stored response to replay");
  const now = toBreakdown(parse271(row.response271));
  const stored = row.breakdown as Breakdown | null;
  const differences = stored ? FIELDS.filter((f) => stored[f] !== now[f]).map((f) => ({ field: f, stored: stored[f], replayed: now[f] })) : [];
  return {
    differences,
    verdict: differences.length
      ? "Our side: the stored values differ from what the mapper reads in the same 271."
      : "Their side: the mapper reads the same values again, so the problem is in the payer's response.",
  };
}
