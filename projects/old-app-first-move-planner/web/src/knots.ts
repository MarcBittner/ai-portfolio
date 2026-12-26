import type { Endpoint, Tx, Write } from "./log";

export interface Follower { endpoint: string; table: string; why: "history" | "derived"; count: number; cols: string[] }
export interface Knot { id: string; tables: string[]; endpoints: string[]; writes: number }
export interface Cut { endpoint: string; table: string; count: number; cols: string[]; ops: string[]; with: string[]; parts: string[][] }
export interface Clash { endpoint: string; count: number; move: string[]; stay: string[] }

export const keyOf = (endpoint: string, table: string) => `${endpoint} > ${table}`;
const DERIVED = /(_count|_counter|_cache|_cached)$|^(last|latest)_\w+_(at|on)$/;

/** The writes that must happen together. A write that may follow later is not among them, but one owner always stays. */
export function together(e: Endpoint, tx: Tx, follows: Set<string>): Write[] {
  const kept = tx.writes.filter((w) => !follows.has(keyOf(e.id, w.table)));
  return kept.length ? kept : tx.writes.slice(0, 1);
}

/** Writes that can arrive a moment later without harm: history that nobody changes, and columns that can be counted again. */
export function safeFollowers(endpoints: Endpoint[]): Follower[] {
  const writers = endpoints.filter((e) => e.txs.length);
  const history = new Set<string>();
  for (const table of tablesOf(endpoints)) {
    const by = writers.filter((e) => e.txs.some((t) => t.writes.some((w) => w.table === table)));
    const only = by.every((e) => e.txs.every((t) => t.writes.every((w) => w.table !== table || (w.ops.length === 1 && w.ops[0] === "insert" && !w.locked))));
    const readBack = by.some((e) => e.reads.some((r) => r.table === table));
    if (only && !readBack && by.length >= 3 && by.length * 2 >= writers.length) history.add(table);
  }
  const out = new Map<string, Follower>();
  for (const e of writers) for (const tx of e.txs) {
    if (tx.writes.length < 2) continue;
    for (const w of tx.writes) {
      const derived = w.ops.length === 1 && w.ops[0] === "update" && w.cols.length > 0 && w.cols.every((c) => DERIVED.test(c)) && !w.locked;
      if (!derived && !history.has(w.table)) continue;
      const key = keyOf(e.id, w.table);
      const f = out.get(key) ?? { endpoint: e.id, table: w.table, why: derived ? "derived" : "history", count: 0, cols: w.cols };
      f.count += tx.count;
      out.set(key, f);
    }
  }
  // The same endpoint may also write this table in a way that must not follow.
  return [...out.values()].filter((f) => history.has(f.table) || endpoints.find((e) => e.id === f.endpoint)!.txs.every((t) =>
    t.writes.every((w) => w.table !== f.table || (w.ops.join() === "update" && w.cols.every((c) => DERIVED.test(c))))));
}

export function tablesOf(endpoints: Endpoint[]): string[] {
  return [...new Set(endpoints.flatMap((e) => e.txs.flatMap((t) => t.writes.map((w) => w.table))))].sort();
}

/** Tables that some transaction changes together must have one owner. Each knot is such a group. */
export function knots(endpoints: Endpoint[], follows: Set<string>): Knot[] {
  const parent = new Map(tablesOf(endpoints).map((t) => [t, t]));
  const root = (t: string): string => (parent.get(t) === t ? t : root(parent.get(t)!));
  for (const e of endpoints) for (const tx of e.txs) {
    const ws = together(e, tx, follows);
    for (const w of ws.slice(1)) parent.set(root(w.table), root(ws[0].table));
  }
  const groups = new Map<string, string[]>();
  for (const t of parent.keys()) groups.set(root(t), [...(groups.get(root(t)) ?? []), t]);
  return [...groups.values()].map((tables) => {
    const has = (e: Endpoint) => e.txs.filter((t) => together(e, t, follows).some((w) => tables.includes(w.table)));
    const by = endpoints.filter((e) => has(e).length);
    return { id: tables.join("+"), tables, endpoints: by.map((e) => e.id), writes: by.reduce((n, e) => n + has(e).reduce((m, t) => m + t.count, 0), 0) };
  }).sort((a, b) => b.tables.length - a.tables.length || b.writes - a.writes || a.id.localeCompare(b.id))
    // A table that is only written by followers has no knot of its own to move.
    .filter((k) => k.endpoints.length > 0);
}

/** Single writes that would split a knot if they were allowed to follow later. */
export function cuts(endpoints: Endpoint[], follows: Set<string>): Cut[] {
  const now = knots(endpoints, follows);
  const out: Cut[] = [];
  for (const e of endpoints) {
    const tied = new Map<string, { count: number; w: Write; with: Set<string> }>();
    for (const tx of e.txs) {
      const ws = together(e, tx, follows);
      if (ws.length < 2) continue;
      for (const w of ws) {
        const c = tied.get(w.table) ?? { count: 0, w, with: new Set<string>() };
        c.count += tx.count;
        for (const o of ws) if (o.table !== w.table) c.with.add(o.table);
        tied.set(w.table, c);
      }
    }
    for (const [table, c] of tied) {
      if (c.w.ops.join() !== "update" || c.w.locked) continue;  // a new row or a locked one is the point of the transaction
      const knot = now.find((k) => k.tables.includes(table))!;
      const after = knots(endpoints, new Set([...follows, keyOf(e.id, table)]));
      const parts = after.filter((k) => k.tables.every((t) => knot.tables.includes(t)));
      if (parts.length > 1) {
        out.push({ endpoint: e.id, table, count: c.count, cols: c.w.cols, ops: c.w.ops, with: [...c.with].sort(), parts: parts.map((p) => p.tables).sort((a, b) => a.length - b.length) });
      }
    }
  }
  return out.sort((a, b) => a.count - b.count);
}

/** What goes wrong when these endpoints move and the others stay. */
export function conflicts(endpoints: Endpoint[], follows: Set<string>, chosen: Set<string>) {
  const moved = new Set<string>();
  for (const e of endpoints) if (chosen.has(e.id)) for (const tx of e.txs) for (const w of together(e, tx, follows)) moved.add(w.table);
  const split: Clash[] = [], second: Clash[] = [];
  for (const e of endpoints) {
    if (chosen.has(e.id)) continue;
    let torn = 0, both = 0;
    const move = new Set<string>(), stay = new Set<string>();
    for (const tx of e.txs) {
      const ws = together(e, tx, follows).map((w) => w.table);
      const inside = ws.filter((t) => moved.has(t));
      if (!inside.length) continue;
      inside.forEach((t) => move.add(t));
      if (inside.length < ws.length) { torn += tx.count; ws.filter((t) => !moved.has(t)).forEach((t) => stay.add(t)); } else both += tx.count;
    }
    const clash = { endpoint: e.id, move: [...move].sort(), stay: [...stay].sort() };
    if (torn) split.push({ ...clash, count: torn });
    else if (both) second.push({ ...clash, count: both });
  }
  const most = (a: Clash, b: Clash) => b.count - a.count || a.endpoint.localeCompare(b.endpoint);
  return { tables: [...moved].sort(), split: split.sort(most), second: second.sort(most) };
}
