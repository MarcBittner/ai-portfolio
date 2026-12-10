import { createHash } from "node:crypto";
import type { PGlite, Transaction } from "@electric-sql/pglite";
import { BUSINESSES, CONSUMERS, FIELDS } from "./data.ts";

export const READ_SQL = "select field, value from policy_fields where consumer_id = $1";

export class Refused extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function business(id: string) {
  const b = BUSINESSES.find((x) => x.id === id);
  if (!b) throw new Refused(401, "unknown API key");
  return b;
}

function consumer(id: string) {
  const c = CONSUMERS.find((x) => x.id === id);
  if (!c) throw new Refused(404, "no such consumer");
  return c;
}

type Entry = { seq: number; at: string; business_id: string; consumer_id: string; action: string; fields: string[] };

export function entryHash(prev: string, e: Entry): string {
  return createHash("sha256")
    .update(JSON.stringify([prev, e.seq, e.at, e.business_id, e.consumer_id, e.action, e.fields]))
    .digest("hex");
}

async function log(tx: Transaction, business_id: string, consumer_id: string, action: string, fields: string[]) {
  const last = (await tx.query<{ seq: number; hash: string }>("select seq, hash from access_log order by seq desc limit 1")).rows[0];
  const e = { seq: (last?.seq ?? 0) + 1, at: new Date().toISOString(), business_id, consumer_id, action, fields };
  const prev = last?.hash ?? "start";
  await tx.query("insert into access_log values ($1, $2, $3, $4, $5, $6, $7, $8)", [
    e.seq, e.at, business_id, consumer_id, action, fields, prev, entryHash(prev, e),
  ]);
}

// The read has no permission filter of its own: row-level security decides which fields exist for this caller.
// The log row is written in the same transaction, so data is never returned unrecorded.
export async function readPolicy(db: PGlite, businessId: string, consumerId: string) {
  business(businessId);
  consumer(consumerId);
  return db.transaction(async (tx) => {
    await tx.query("select set_config('app.business', $1, true)", [businessId]);
    await tx.exec("set local role api_reader");
    const rows = (await tx.query<{ field: string; value: string }>(READ_SQL, [consumerId])).rows;
    await tx.exec("reset role");
    const got = Object.fromEntries(rows.map((r) => [r.field, r.value]));
    const returned = Object.keys(FIELDS).filter((f) => f in got);
    await log(tx, businessId, consumerId, returned.length ? "read" : "read: nothing shared", returned);
    return {
      consumer: consumerId,
      requested_by: businessId,
      policy: Object.fromEntries(returned.map((f) => [f, got[f]])),
      withheld: Object.keys(FIELDS).filter((f) => !(f in got)),
    };
  });
}

export async function grant(db: PGlite, businessId: string, consumerId: string, fields: unknown) {
  const b = business(businessId);
  consumer(consumerId);
  if (!Array.isArray(fields) || !fields.length) throw new Refused(400, "choose at least one field");
  const asked = [...new Set(fields.map(String))];
  const outside = asked.filter((f) => !b.allowed.includes(f));
  if (outside.length) throw new Refused(403, `outside this business's purpose: ${outside.join(", ")}`);
  await db.transaction(async (tx) => {
    await tx.query(
      "insert into consents (consumer_id, business_id, fields, expires_at) values ($1, $2, $3, now() + interval '30 days')",
      [consumerId, businessId, asked],
    );
    await log(tx, businessId, consumerId, "consumer consented", asked);
  });
  return { granted: asked };
}

export async function revoke(db: PGlite, businessId: string, consumerId: string) {
  business(businessId);
  consumer(consumerId);
  return db.transaction(async (tx) => {
    const res = await tx.query(
      "update consents set revoked_at = now() where business_id = $1 and consumer_id = $2 and revoked_at is null",
      [businessId, consumerId],
    );
    await log(tx, businessId, consumerId, "consumer revoked", []);
    return { revoked: res.affectedRows ?? 0 };
  });
}

export async function auditLog(db: PGlite) {
  const rows = (await db.query<Entry & { prev_hash: string; hash: string }>("select * from access_log order by seq")).rows;
  let prev = "start";
  let brokenAt: number | null = null;
  for (const r of rows) {
    if (r.prev_hash !== prev || entryHash(prev, r) !== r.hash) {
      brokenAt = r.seq;
      break;
    }
    prev = r.hash;
  }
  return { intact: brokenAt === null, broken_at: brokenAt, entries: rows };
}

export async function editLogAsApiRole(db: PGlite) {
  try {
    await db.transaction(async (tx) => {
      await tx.exec("set local role api_reader");
      await tx.exec("update access_log set fields = '{}'");
    });
    return { refused: false, database_said: "update succeeded" };
  } catch (e) {
    return { refused: true, database_said: (e as Error).message };
  }
}

// Demo only: edits history as the database owner to show that the hash chain notices.
export async function tamper(db: PGlite) {
  const res = await db.query<{ seq: number }>(
    "update access_log set fields = '{}' where seq = (select min(seq) from access_log where cardinality(fields) > 0) returning seq",
  );
  if (!res.rows.length) throw new Refused(409, "nothing to edit yet: run step 1 first");
  return { edited: res.rows[0].seq };
}
