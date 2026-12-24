import type { Pool, PoolClient } from "pg";
import { DEFAULT_SETTINGS, TRIGGER_BIT, fixesIn, maskOf } from "../shared/fixes.ts";
import { blockers, brokenBy, cheapest } from "../shared/rules.ts";
import type { Blocker, Rules } from "../shared/rules.ts";
import type { ChangeEvent, Dataset, Evidence, FixId, Party, SplitParty, WeddingEvidence } from "../shared/types.ts";
import { readSql } from "./config.ts";
import { transaction } from "./db.ts";
import { attending, gatherEvidence } from "./evidence.ts";
import { Refused } from "./intake.ts";
import { buildSample } from "./sample.ts";

export async function prepare(pool: Pool): Promise<void> {
  await pool.query(readSql("schema.sql"));
  await transaction(pool, async (c) => {
    await lock(c);
    const { rowCount } = await c.query("SELECT 1 FROM board");
    if (!rowCount) await load(c);
  });
}

/** One writer at a time: a move is only right if nothing changes between the check and the write. */
const lock = (c: PoolClient) => c.query("SELECT pg_advisory_xact_lock(4125)");

async function load(c: PoolClient): Promise<void> {
  const sample = buildSample();
  await c.query("DELETE FROM wedding; DELETE FROM board");
  await c.query("INSERT INTO board (as_of) VALUES ($1)", [sample.asOf]);
  await c.query(`INSERT INTO wedding SELECT e->>'id', e->>'couple', (e->>'date')::date FROM jsonb_array_elements($1::jsonb) AS t(e)`,
    [JSON.stringify(sample.weddings)]);
  await c.query(
    `INSERT INTO phone SELECT w->>'id', p->>'owner', p->>'app', (p->>'lastSeen')::date, p->'unsent', p->'website'
       FROM jsonb_array_elements($1::jsonb) AS t(w), jsonb_array_elements(w->'phones') AS u(p)`, [JSON.stringify(sample.weddings)]);
  await c.query(
    `INSERT INTO firebase_party SELECT w->>'id', p->>'id', p->>'updateTime', p->'party'
       FROM jsonb_array_elements($1::jsonb) AS t(w), jsonb_array_elements(w->'parties') AS u(p)`, [JSON.stringify(sample.weddings)]);
  await queue(c, sample.events);
}

const queue = (c: PoolClient, events: ChangeEvent[]) => c.query(
  `INSERT INTO queue_event (id, wedding, party, op, update_time, before, after)
   SELECT e->>'id', e->>'wedding', e->>'party', e->>'op', e->>'updateTime', nullif(e->'before', 'null'), nullif(e->'after', 'null')
     FROM jsonb_array_elements($1::jsonb) WITH ORDINALITY AS t(e, ord) ORDER BY ord`, [JSON.stringify(events)]);

export const reset = (pool: Pool): Promise<void> => transaction(pool, async (c) => { await lock(c); await load(c); });

async function readDatasetRows(c: PoolClient): Promise<Dataset & { shipped: number; stores: Map<string, "firebase" | "postgres"> }> {
  const board = (await c.query("SELECT as_of, shipped FROM board")).rows[0];
  const weddings = (await c.query(
    `SELECT w.id, w.couple, w.date, w.store,
       (SELECT coalesce(jsonb_agg(jsonb_build_object('id', f.party, 'updateTime', f.update_time, 'party', f.doc) ORDER BY f.party), '[]')
          FROM firebase_party f WHERE f.wedding = w.id) AS parties,
       (SELECT coalesce(jsonb_agg(jsonb_build_object('owner', p.owner, 'app', p.app, 'lastSeen', p.last_seen) ORDER BY p.owner), '[]')
          FROM phone p WHERE p.wedding = w.id) AS phones
     FROM wedding w ORDER BY w.date, w.id`)).rows;
  const events = (await c.query(
    `SELECT id, wedding, party, op, update_time AS "updateTime", before, after, false AS direct FROM queue_event ORDER BY seq`)).rows;
  return {
    asOf: board.as_of, shipped: board.shipped, events,
    stores: new Map(weddings.map((w) => [w.id, w.store])),
    weddings: weddings.map(({ store: _, ...w }) => w),
  };
}

/** The replay is the slow part, and a wedding's result only changes with its own documents, phones and queue. */
const replayed = new Map<string, { text: string; evidence: WeddingEvidence }>();

async function replayChanged(c: PoolClient, data: Dataset): Promise<WeddingEvidence[]> {
  const events = Map.groupBy(data.events, (e) => e.wedding);
  const texts = new Map(data.weddings.map((w) => [w.id, JSON.stringify([w, events.get(w.id)])]));
  const changed = data.weddings.filter((w) => replayed.get(w.id)?.text !== texts.get(w.id));
  const fresh = new Map<string, WeddingEvidence>();
  if (changed.length) {
    const part = { asOf: data.asOf, weddings: changed, events: changed.flatMap((w) => events.get(w.id) ?? []) };
    for (const evidence of await gatherEvidence(c, part)) {
      fresh.set(evidence.id, evidence);
      replayed.set(evidence.id, { text: texts.get(evidence.id)!, evidence });
    }
  }
  return data.weddings.map((w) => fresh.get(w.id) ?? replayed.get(w.id)!.evidence);
}

const same = (a: Party | null, b: Party | null): boolean =>
  a === b || (!!a && !!b && a.name === b.name && a.rsvp === b.rsvp && a.seats === b.seats && a.meal === b.meal);

export function compareSides(base: Map<string, Party>, phone: Map<string, Party>, website: Map<string, Party>): SplitParty[] {
  const split: SplitParty[] = [];
  for (const id of [...new Set([...base.keys(), ...phone.keys(), ...website.keys()])].sort()) {
    const b = base.get(id) ?? null, p = phone.get(id) ?? null, w = website.get(id) ?? null;
    if (same(p, w)) continue;
    split.push({ party: id, base: b, phone: p, website: w, conflict: !same(p, b) && !same(w, b) });
  }
  return split;
}

async function sides(c: PoolClient, wedding: string) {
  const read = async (table: "base_party" | "firebase_party" | "moved_party") => {
    const { rows } = await c.query<{ party: string; doc: Party }>(`SELECT party, doc FROM ${table} WHERE wedding = $1`, [wedding]);
    return new Map(rows.map((r) => [r.party, r.doc]));
  };
  return { base: await read("base_party"), phone: await read("firebase_party"), website: await read("moved_party") };
}

async function board(c: PoolClient): Promise<Evidence> {
  const { shipped, stores, ...data } = await readDatasetRows(c);
  const weddings: WeddingEvidence[] = [];
  for (const w of await replayChanged(c, data)) {
    if (stores.get(w.id) !== "postgres") { weddings.push(w); continue; }
    const s = await sides(c, w.id);
    weddings.push({ ...w, store: "postgres", headcount: attending(s.website.values()), split: compareSides(s.base, s.phone, s.website) });
  }
  return { asOf: data.asOf, shipped, weddings };
}

export const readBoard = (pool: Pool): Promise<Evidence> => transaction(pool, board);

const WHY: Record<Blocker, string> = {
  moved: "it was already moved",
  frozen: "its wedding day is too close",
  different: "its two guest lists do not match",
  "old-phone": "an old app still writes straight to Firebase",
};

export interface MoveResult { moved: string[]; refused: { id: string; couple: string; reason: string }[]; board: Evidence }

export const move = (pool: Pool, ids: string[], rules: Rules): Promise<MoveResult> => transaction(pool, async (c) => {
  await lock(c);
  const now = await board(c);
  const moved: string[] = [], refused: MoveResult["refused"] = [];
  for (const id of new Set(ids)) {
    const w = now.weddings.find((x) => x.id === id);
    const found = w ? blockers(w, now.asOf, now.shipped, rules) : [];
    if (!w) refused.push({ id, couple: id, reason: "there is no such wedding" });
    else if (found.length) refused.push({ id, couple: w.couple, reason: found.map((b) => WHY[b]).join(", and ") });
    else moved.push(id);
  }
  if (!moved.length) throw new Refused(409, `Nothing was moved. ${refused.map((r) => `${r.couple}: ${r.reason}.`).join(" ")}`, { refused });
  for (const table of ["moved_party", "base_party"]) {
    await c.query(`INSERT INTO ${table} SELECT wedding, party, doc FROM firebase_party WHERE wedding = ANY($1)`, [moved]);
  }
  await c.query("UPDATE wedding SET store = 'postgres' WHERE id = ANY($1)", [moved]);
  return { moved, refused, board: await board(c) };
});

export const ship = (pool: Pool, ids: FixId[]): Promise<Evidence> => transaction(pool, async (c) => {
  await lock(c);
  const now = await board(c);
  const next = now.shipped | maskOf(ids);
  if (next === now.shipped) throw new Refused(409, "These fixes are already live.");
  const broken = brokenBy(now.weddings, now.shipped, next);
  if (broken.length) {
    const rescue = cheapest(next, DEFAULT_SETTINGS, (mask) => brokenBy(now.weddings, now.shipped, mask).length === 0) ?? [];
    const names = fixesIn(next & ~now.shipped).map((f) => `“${f.name}”`).join(" and ");
    throw new Refused(409,
      `Not shipped. ${names} would make ${broken.length} ${broken.length === 1 ? "wedding" : "weddings"} wrong that ${broken.length === 1 ? "matches" : "match"} today: ${broken.map((w) => w.couple).join(", ")}.${rescue.length ? ` Ship ${rescue.map((f) => `“${f.name}”`).join(" and ")} with it.` : ""}`,
      { broken: broken.map((w) => w.id), shipWith: rescue.map((f) => f.id) });
  }
  await c.query("UPDATE board SET shipped = $1", [next]);
  return board(c);
});

export const reconnect = (pool: Pool): Promise<{ weddings: string[]; board: Evidence }> => transaction(pool, async (c) => {
  await lock(c);
  const { rows } = await c.query(
    `SELECT p.* FROM phone p JOIN wedding w ON w.id = p.wedding
      WHERE w.store = 'postgres' AND p.unsent IS NOT NULL ORDER BY p.wedding`);
  if (!rows.length) {
    throw new Refused(409, "No moved wedding has an old phone with an answer waiting. Either nothing was moved yet, or the phones have sent everything.");
  }
  const { as_of: asOf, shipped } = (await c.query("SELECT as_of, shipped FROM board")).rows[0];
  for (const row of rows) {
    if (row.website) {
      await c.query("UPDATE moved_party SET doc = $3 WHERE wedding = $1 AND party = $2", [row.wedding, row.website.party, row.website.after]);
    }
    await c.query("UPDATE firebase_party SET doc = $3, update_time = $4 WHERE wedding = $1 AND party = $2",
      [row.wedding, row.unsent.party, row.unsent.after, `${asOf}T09:30:00.000000Z`]);
    await c.query("UPDATE phone SET unsent = NULL, website = NULL, last_seen = $3 WHERE wedding = $1 AND owner = $2",
      [row.wedding, row.owner, asOf]);
    if (shipped & TRIGGER_BIT) {
      const s = await sides(c, row.wedding);
      if (!compareSides(s.base, s.phone, s.website).some((p) => p.conflict)) await merge(c, row.wedding, {}, asOf, false);
    }
  }
  return { weddings: rows.map((r) => r.wedding), board: await board(c) };
});

export type Side = "phone" | "website";

async function merge(c: PoolClient, wedding: string, choices: Record<string, Side>, asOf: string, back: boolean): Promise<void> {
  const s = await sides(c, wedding);
  const split = compareSides(s.base, s.phone, s.website);
  const open = split.filter((p) => p.conflict && !Object.hasOwn(choices, p.party));
  if (open.length) {
    throw new Refused(409, `Both sides changed ${open.map((p) => (p.website ?? p.phone ?? p.base)!.name).join(", ")}. Choose which answer counts.`,
      { conflicts: open.map((p) => p.party) });
  }
  const merged = new Map(s.website);
  for (const p of split) {
    const side = p.conflict ? choices[p.party]! : same(p.phone, p.base) ? "website" : "phone";
    const doc = p[side];
    if (doc) merged.set(p.party, doc);
    else merged.delete(p.party);
  }
  const docs = JSON.stringify([...merged].map(([party, doc]) => ({ party, doc })));
  const stamp = `${asOf}T10:00:00.000000Z`;
  await c.query("DELETE FROM firebase_party f WHERE wedding = $1 AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements($2::jsonb) AS t(e) WHERE e->>'party' = f.party)", [wedding, docs]);
  await c.query(
    `INSERT INTO firebase_party SELECT $1, e->>'party', $3, e->'doc' FROM jsonb_array_elements($2::jsonb) AS t(e)
     ON CONFLICT (wedding, party) DO UPDATE SET doc = excluded.doc, update_time = excluded.update_time
       WHERE firebase_party.doc IS DISTINCT FROM excluded.doc`, [wedding, docs, stamp]);
  await c.query("DELETE FROM moved_party WHERE wedding = $1", [wedding]);
  await c.query("DELETE FROM base_party WHERE wedding = $1", [wedding]);
  if (!back) {
    for (const table of ["moved_party", "base_party"]) {
      await c.query(`INSERT INTO ${table} SELECT wedding, party, doc FROM firebase_party WHERE wedding = $1`, [wedding]);
    }
    return;
  }
  await c.query("UPDATE wedding SET store = 'firebase' WHERE id = $1", [wedding]);
  // The API queues what changed since the move, so the worker's copy starts from the settled list.
  await c.query(
    `INSERT INTO queue_event (id, wedding, party, op, update_time, before, after)
     SELECT 'settle-' || f.party || '-' || (SELECT coalesce(max(seq), 0) FROM queue_event), f.wedding, f.party, 'set', f.update_time, last.after, f.doc
       FROM firebase_party f
       LEFT JOIN LATERAL (SELECT q.after, q.update_time FROM queue_event q WHERE q.wedding = f.wedding AND q.party = f.party
                           ORDER BY q.update_time COLLATE "C" DESC, q.seq DESC LIMIT 1) last ON true
      WHERE f.wedding = $1 AND last.after IS DISTINCT FROM f.doc`, [wedding]);
}

export const settle = (pool: Pool, wedding: string, action: "carry" | "back", choices: Record<string, Side>): Promise<Evidence> =>
  transaction(pool, async (c) => {
    await lock(c);
    const row = (await c.query("SELECT store FROM wedding WHERE id = $1", [wedding])).rows[0];
    if (!row) throw new Refused(404, "There is no such wedding.");
    if (row.store !== "postgres") throw new Refused(409, "This wedding reads from Firebase already.");
    const { as_of: asOf } = (await c.query("SELECT as_of FROM board")).rows[0];
    await merge(c, wedding, choices, asOf, action === "back");
    return board(c);
  });

export const check = (pool: Pool, data: Dataset): Promise<Evidence> => transaction(pool, async (c) => ({
  asOf: data.asOf, shipped: 0, weddings: (await gatherEvidence(c, data)).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0)),
}));
