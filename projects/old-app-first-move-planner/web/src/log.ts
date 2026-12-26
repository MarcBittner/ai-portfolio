export interface Write { table: string; ops: string[]; cols: string[]; locked: boolean }
export interface Tx { count: number; writes: Write[] }
export interface Read { table: string; count: number; fresh: boolean }
export interface Endpoint { id: string; calls: number; failed: number; txs: Tx[]; reads: Read[] }
export interface Log { endpoints: Endpoint[]; requests: number; statements: number; unplaced: number; lines: number }

interface Request { id: string; open: Map<string, Write> | null; locks: Set<string>; done: Write[][]; reads: Map<string, boolean>; failed: boolean }

const PREFIX = /^[DIWEFA], \[[^\]]*\]\s+\w+ -- [^:]*:\s?/;
const TAGS = /^((?:\[[^\]\s][^\]]*\]\s*)*)(.*)$/s;
const COLOUR = /\u001b\[[\d;]*m/g;
const SQL = /\(\d+(?:\.\d+)?ms\)\s+(.*)$/s;
const NAME = /(?:["`]?\w+["`]?\.)?["`]?(\w+)["`]?/.source;
const INSERT = new RegExp(`^INSERT\\s+(?:IGNORE\\s+)?INTO\\s+${NAME}`, "i");
const UPDATE = new RegExp(`^UPDATE\\s+${NAME}\\s+SET\\s+(.*)$`, "is");
const UPSERT = /\bON (?:CONFLICT\b.*\bDO|DUPLICATE KEY) UPDATE\b/is;
const DELETE = new RegExp(`^DELETE\\s+FROM\\s+${NAME}`, "i");
const FROM = new RegExp(`\\b(?:FROM|JOIN)\\s+${NAME}`, "gi");
const OWN_TABLES = new Set(["schema_migrations", "ar_internal_metadata"]);

function pathOf(raw: string): string {
  const path = raw.split("?")[0].replace(/\/+$/, "") || "/";
  return path.split("/").map((p) => (/^\d+$/.test(p) || /^[0-9a-f]{8}-?[0-9a-f-]{20,}$/i.test(p) ? ":id" : p)).join("/");
}

/** The columns an UPDATE sets. The time stamp that Rails always sets says nothing. */
function columns(set: string): string[] {
  const body = set.split(/\s+WHERE\s+/i)[0];
  const names = [...body.matchAll(/(?:^|,)\s*(?:["`]?\w+["`]?\.)?["`]?(\w+)["`]?\s*=/g)].map((m) => m[1]);
  return [...new Set(names)].filter((n) => n !== "updated_at").sort();
}

/** Reads a Rails log with its SQL lines: which request wrote which tables, and what it wrote in one transaction. */
export function readLog(text: string): Log {
  const open = new Map<string, Request>();
  const found = new Map<string, { calls: number; failed: number; txs: Map<string, Tx>; reads: Map<string, Read> }>();
  let statements = 0, unplaced = 0, requests = 0, lines = 0;

  const close = (key: string) => {
    const r = open.get(key);
    if (!r) return;
    open.delete(key);
    requests++;
    const e = found.get(r.id) ?? { calls: 0, failed: 0, txs: new Map(), reads: new Map() };
    found.set(r.id, e);
    e.calls++;
    if (r.failed) e.failed++;
    for (const writes of r.done) {
      const sorted = [...writes].sort((a, b) => a.table.localeCompare(b.table));
      const name = JSON.stringify(sorted);
      const tx = e.txs.get(name) ?? { count: 0, writes: sorted };
      tx.count++;
      e.txs.set(name, tx);
    }
    for (const [table, fresh] of r.reads) {
      const read = e.reads.get(table) ?? { table, count: 0, fresh: false };
      read.count++;
      read.fresh ||= fresh;
      e.reads.set(table, read);
    }
  };
  const begin = (key: string, id: string) => {
    close(key);
    open.set(key, { id, open: null, locks: new Set(), done: [], reads: new Map(), failed: false });
  };
  const write = (r: Request, table: string, ops: string[], cols: string[]) => {
    if (OWN_TABLES.has(table)) return;
    if (!r.open) { r.done.push([{ table, ops, cols, locked: false }]); return; }
    const w = r.open.get(table) ?? { table, ops: [], cols: [], locked: false };
    w.ops = [...new Set([...w.ops, ...ops])].sort();
    w.cols = [...new Set([...w.cols, ...cols])].sort();
    r.open.set(table, w);
  };

  for (const raw of text.split("\n")) {
    if (!raw.trim()) continue;
    lines++;
    const m = TAGS.exec(raw.replace(COLOUR, "").replace(PREFIX, "").replace(/\r$/, ""))!;
    const key = m[1].replace(/\s+/g, "");
    const line = m[2];
    const started = /^\s*Started (GET|POST|PUT|PATCH|DELETE|HEAD) "([^"]*)"/.exec(line);
    if (started) { begin(key, `${started[1]} ${pathOf(started[2])}`); continue; }
    const job = /^\s*Performing ([\w:]+)/.exec(line);
    if (job) { begin(key, job[1]); continue; }
    const r = open.get(key);
    const ended = /^\s*Completed (\d{3})\b/.exec(line);
    if (ended) { if (r) r.failed ||= ended[1][0] === "5"; close(key); continue; }
    if (/^\s*Performed [\w:]+/.test(line)) { close(key); continue; }
    if (/^\s*Error performing [\w:]+/.test(line)) { if (r) r.failed = true; close(key); continue; }
    const found = SQL.exec(line);
    if (!found || /^\s*(CACHE|SCHEMA)\b/.test(line)) continue;
    const sql = found[1].trim();
    if (/^(BEGIN|START TRANSACTION)\b/i.test(sql)) { if (r) { r.open = new Map(); r.locks = new Set(); } continue; }
    if (/^COMMIT\b/i.test(sql)) {
      if (r?.open) {
        for (const [t, w] of r.open) w.locked = r.locks.has(t);
        for (const t of r.locks) if (!r.open.has(t)) r.open.set(t, { table: t, ops: ["lock"], cols: [], locked: true });
        if ([...r.open.values()].some((w) => w.ops[0] !== "lock")) r.done.push([...r.open.values()]);
        r.open = null;
      }
      continue;
    }
    if (/^ROLLBACK\b(?!\s+TO)/i.test(sql)) { if (r) r.open = null; continue; }
    const insert = INSERT.exec(sql), update = UPDATE.exec(sql), remove = DELETE.exec(sql);
    if (insert || update || remove || /^SELECT\b/i.test(sql)) {
      statements++;
      if (!r) { unplaced++; continue; }
      if (insert) write(r, insert[1], UPSERT.test(sql) ? ["insert", "update"] : ["insert"], []);
      else if (update) write(r, update[1], ["update"], columns(update[2]));
      else if (remove) write(r, remove[1], ["delete"], []);
      else {
        const lock = /\bFOR (NO KEY )?UPDATE\b/i.test(sql);
        for (const t of sql.matchAll(FROM)) {
          if (OWN_TABLES.has(t[1])) continue;
          r.reads.set(t[1], (r.reads.get(t[1]) ?? false) || r.open !== null);
          if (lock) r.locks.add(t[1]);
        }
      }
    }
  }
  for (const key of [...open.keys()]) close(key);
  const endpoints = [...found].map(([id, e]) => ({
    id, calls: e.calls, failed: e.failed, txs: [...e.txs.values()], reads: [...e.reads.values()].sort((a, b) => a.table.localeCompare(b.table)),
  })).sort((a, b) => a.id.localeCompare(b.id));
  return { endpoints, requests, statements, unplaced, lines };
}
