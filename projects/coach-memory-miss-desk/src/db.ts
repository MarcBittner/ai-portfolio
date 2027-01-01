import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import type pg from "pg";
import { classify, tokensOf } from "./extract.ts";
import { parseConversation, type Said } from "./parse.ts";
import type { Db } from "./recall.ts";
import { SAMPLE } from "./sample.ts";
import type { Case, Label, Policy } from "./types.ts";

export const START: Policy = { write: "facts", update: "keep", fadeDays: 0, notes: 4, room: 60, healthFirst: false };
export type StoredCase = Case & { memberKey: string };

export async function tx<T>(pool: pg.Pool, work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    const out = await work(c);
    await c.query("COMMIT");
    return out;
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}

export async function addLines(db: Db, ws: string, member: string, prefix: string, said: Said[]): Promise<{ id: string; text: string }[]> {
  const order = said.map((s, i) => ({ s, i })).sort((a, b) => a.s.saidOn.localeCompare(b.s.saidOn) || a.i - b.i);
  const rows = order.map(({ s, i }, seq) => ({ id: `${prefix}-${i}`, seq, said_on: s.saidOn, speaker: s.speaker, text: s.text, tokens: tokensOf(s.text),
    ...(s.speaker === "member" ? classify(s.text) : { kind: null, topic: null, changes: false }) }));
  await db.query(
    `INSERT INTO line (id, ws, member, seq, said_on, speaker, text, kind, topic, changes, tokens)
     SELECT r.id, $1, $2, r.seq, r.said_on, r.speaker, r.text, r.kind, r.topic, r.changes, r.tokens
     FROM jsonb_to_recordset($3::jsonb) AS r(id text, seq int, said_on date, speaker text, text text, kind text, topic text, changes boolean, tokens int)`,
    [ws, member, JSON.stringify(rows)]);
  return said.map((s, i) => ({ id: `${prefix}-${i}`, text: s.text }));
}

export async function addCase(db: Db, ws: string, ord: number, c: Omit<Case, "own"> & { memberKey: string }): Promise<void> {
  await db.query(
    `INSERT INTO test_case (id, ws, ord, title, member, name, asked, message, serious, labels) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)`,
    [c.id, ws, ord, c.title, c.memberKey, c.member, c.asked, c.message, c.serious, JSON.stringify(c.labels)]);
}

export async function migrate(pool: pg.Pool): Promise<void> {
  await pool.query(readFileSync(new URL("./schema.sql", import.meta.url), "utf8"));
  await tx(pool, async (db) => {
    let ord = 0;
    for (const m of SAMPLE) {
      const key = m.name.toLowerCase();
      const { lines, errors } = parseConversation(m.talk);
      if (errors.length) throw new Error(`${m.name}: ${errors[0]}`);
      const stored = await addLines(db, "", key, key, lines);
      const find = (piece: string) => {
        const hit = stored.filter((l) => l.text.includes(piece));
        if (hit.length !== 1) throw new Error(`${m.name}: "${piece}" names ${hit.length} lines`);
        return hit[0]!.id;
      };
      for (const c of m.cases) {
        const labels: Label[] = [
          ...(c.need ?? []).map((p) => ({ lineId: find(p), want: "need" as const })),
          ...(c.ban ?? []).map(([p, b]) => ({ lineId: find(p), want: "ban" as const, because: find(b) })),
        ];
        ord++;
        await addCase(db, "", ord, { id: `s${ord}`, title: c.title, member: m.name, memberKey: key, asked: c.asked, message: c.message, serious: c.serious ?? false, labels });
      }
    }
  });
}

export async function cases(db: Db, ws: string, id?: string): Promise<StoredCase[]> {
  const { rows } = await db.query(
    `SELECT id, title, name, member, to_char(asked, 'YYYY-MM-DD') AS asked, message, serious, labels, ws <> '' AS own
     FROM test_case WHERE ws IN ('', $1) AND ($2::text IS NULL OR id = $2) ORDER BY own DESC, ord`, [ws, id ?? null]);
  return rows.map((r) => ({ id: r.id, title: r.title, member: r.name, memberKey: r.member, asked: r.asked, message: r.message, serious: r.serious, labels: r.labels, own: r.own }));
}

export const newId = (): string => randomUUID();
