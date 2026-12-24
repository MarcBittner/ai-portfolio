import { EngineDied, type Pg, type PgError } from "./load.ts";
import { type Func, type Link, type Model, type Table, ownerOf, quote } from "./tenancy.ts";
import { type Twins, claims, first, literal, ownerId, userOf, whereKey } from "./twins.ts";
import type { Actor, Cell, ObjectResult, Op, Row, Side, State } from "./types.ts";

export const GRID: [Actor, Op][] = [
  ["anon", "read"], ["anon", "change"], ["member", "read"], ["member", "change"], ["member", "add"], ["member", "delete"],
];
const NOT_YET = "The review stopped before this was tried.";
const CALLS = 60;

/** What one attempt got hold of. `rows` are rows of the side that was aimed at. */
interface Try { rows: Row[]; setup: string[]; sql: string; error: string | null; denied: boolean; note?: string }

export interface Probe {
  pg: Pg; model: Model; twins: Twins;
  settings: Record<string, string>;
  marks: Record<Side, Set<string>>;
}

export const blank = (state: State, reason: string): Cell => ({ state, reason, setup: [], sql: "", role: "", user: "", rows: [], own: null });

/** Values that occur in the rows of one customer only: keys, and the text that names the side. */
export function makeProbe(pg: Pg, model: Model, twins: Twins): Probe {
  const values = (side: Side) => new Set([...twins.rows[side]].flatMap(([name, rows]) => {
    const table = model.tables.get(name)!;
    return rows.flatMap((row) => Object.entries(row).filter(([col, v]) => v !== null && v.length >= 4 && (/\D/.test(v) || table.key.includes(col) || table.links.some((l) => l.cols.includes(col)))).map(([, v]) => v!));
  }));
  const [a, b] = [values("A"), values("B")];
  const policies = [...model.tables.values()].flatMap((t) => t.policies.map((p) => `${p.using} ${p.check}`)).concat(model.functions.map((f) => f.body)).join(" ");
  const names = [...policies.matchAll(/current_setting\('([\w.]+)'/g)].map((m) => m[1]!).filter((name) => !name.startsWith("request."));
  return { pg, model, twins, settings: Object.fromEntries(names.map((name) => [name, /user|uid/i.test(name) ? "user" : "owner"])), marks: { A: a.difference(b), B: b.difference(a) } };
}

/** Does this row carry anything that only this customer has? */
export function belongs(probe: Probe, row: Row, side: Side): boolean {
  return Object.values(row).some((value) => value !== null &&
    (probe.marks[side].has(value) || (value.length > 8 && [...probe.marks[side]].some((mark) => mark.length >= 8 && /\D/.test(mark) && value.includes(mark)))));
}

export function signIn(probe: Probe, actor: Actor): string[] {
  const user = userOf(probe.model, probe.twins, "A");
  const owner = ownerId(probe.model, probe.twins, "A");
  const token = actor === "anon" ? '{"role":"anon"}' : claims(probe.model, user, owner);
  const settings = actor === "anon" ? [] : Object.entries(probe.settings);
  return [
    `set local role ${actor === "anon" ? "anon" : "authenticated"}`,
    `select set_config('request.jwt.claims', ${literal(token)}, true)`,
    ...settings.map(([name, kind]) => `select set_config('${name}', ${literal(kind === "user" ? user : owner)}, true)`),
  ];
}

/** Runs one statement as a restricted user, looks at the result as the superuser, and rolls everything back. */
async function attempt(probe: Probe, actor: Actor, setup: string[], sql: string, find: (rows: Row[]) => Row[] | Promise<Row[]>): Promise<Try> {
  return probe.pg.discard(async () => {
    for (const step of [...setup, ...signIn(probe, actor)]) await probe.pg.rows(step);
    try {
      const rows = await probe.pg.rows(sql);
      await probe.pg.rows("reset role");
      return { rows: await find(rows), setup, sql, error: null, denied: false };
    } catch (error) {
      if (error instanceof EngineDied) throw error;
      return { rows: [], setup, sql, error: (error as Error).message, denied: (error as PgError).code === "42501" };
    }
  });
}

const known = (probe: Probe, side: Side, table: Table): Row[] => probe.twins.rows[side].get(table.name) ?? [];
export function keyOf(table: Table, row: Row): string {
  return JSON.stringify((table.key.length ? table.key : table.columns.map((c) => c.name)).map((col) => row[col]));
}

/** Rows of one customer that this transaction changed, added or removed, as the superuser sees them. */
export async function touched(probe: Probe, side: Side, tables = [...probe.model.tables.values()]): Promise<Row[]> {
  const found: Row[] = [];
  for (const table of tables) {
    const mine = known(probe, side, table);
    if (!mine.length) continue;
    const owner = ownerOf(probe.model, table, "x");
    // Row versions written by this transaction, or by a block inside it, carry its number or a later one.
    const now = await probe.pg.rows(`select x.*, x.xmin::text::bigint >= pg_current_xact_id()::text::bigint as "__new", ${owner ?? "null"}::text as "__owner" from ${table.sql} x`);
    const keys = new Set(mine.map((row) => keyOf(table, row)));
    const ownerValue = ownerId(probe.model, probe.twins, side);
    for (const { __new, __owner, ...row } of now) {
      if (__new === "t" && (keys.has(keyOf(table, row)) || (owner && __owner === ownerValue))) found.push(row);
    }
    const left = new Set(now.map((row) => keyOf(table, row)));
    found.push(...mine.filter((row) => !left.has(keyOf(table, row))));
  }
  return found;
}

function assignment(table: Table): string {
  const free = table.columns.find((c) => /^(text|character varying)/.test(c.base) && !table.key.includes(c.name) && !c.domainChecks && !c.generated &&
    ![...table.links, ...table.checks, ...table.uniques].some((k) => k.cols.includes(c.name)));
  if (free) return `${quote(free.name)} = ${literal("changed by A".slice(0, Number(free.base.match(/\((\d+)\)/)?.[1] ?? 99)))}`;
  const any = table.columns.find((c) => !c.generated && !c.always) ?? table.columns[0]!;
  return `${quote(any.name)} = ${quote(any.name)}`;
}

/** Tries one way to reach the rows of one side in a table. `setup` lets the caller take a policy away first. */
export async function tryTable(probe: Probe, table: Table, actor: Actor, op: Op, side: Side, setup: string[] = []): Promise<Try> {
  const rows = known(probe, side, table);
  const target = rows[0]!;
  const changed = () => touched(probe, side, [table]);
  if (op === "read") {
    const role = actor === "anon" ? "anon" : "authenticated";
    const cols = table.columns.filter((c) => !c.generated).map((c) => quote(c.name));
    const allowed = await probe.pg.rows(`select attname from pg_attribute where attrelid = ${literal(table.sql)}::regclass and attnum > 0 and not attisdropped and has_column_privilege('${role}', attrelid, attnum, 'select')`);
    const partly = allowed.length > 0 && allowed.length < cols.length;
    const list = partly ? allowed.map((row) => quote(row.attname!)).join(", ") : "*";
    const keys = new Set(rows.map((row) => keyOf(table, row)));
    return attempt(probe, actor, setup, `select ${list} from ${table.sql}`, (back) =>
      back.filter((row) => (partly ? belongs(probe, row, side) : keys.has(keyOf(table, row)))));
  }
  if (op === "add") return tryAdd(probe, table, actor, side, setup);

  const verb = op === "change" ? `update ${table.sql} set ${assignment(table)}` : `delete from ${table.sql}`;
  let result = await attempt(probe, actor, setup, `${verb} where ${whereKey(table, target)}`, changed);
  // Without a filter Postgres asks neither the read policy nor the right to read, so a write-only hole shows up here.
  if (!result.rows.length) {
    const wide = await attempt(probe, actor, setup, verb, changed);
    if (wide.rows.length) result = wide;
  }
  if (op === "delete" && !result.rows.length && /violates foreign key/.test(result.error ?? "")) {
    const inbound = [...probe.model.tables.values()].flatMap((t) => t.links.filter((l) => l.to === table.name && l.name).map((l) => `alter table ${t.sql} drop constraint ${quote(l.name!)}`));
    result = { ...await attempt(probe, actor, [...setup, ...inbound], result.sql, changed), note: "Rows in other tables that point here were set aside for this attempt." };
  }
  return result;
}

/** Takes a known row of that side out, then has the restricted user put it in again: the row is valid, so only rights can stop it. */
async function tryAdd(probe: Probe, table: Table, actor: Actor, side: Side, setup: string[]): Promise<Try> {
  const { model, twins } = probe;
  const joining = table === model.membership;
  const toUser = model.owner === model.users ? undefined : table.links.find((link) => link.to === model.users.name);
  const toOwner = table.links.find((link) => link.to === model.owner.name);
  // A membership starts from B's own: the intruder puts themselves into B, the control puts B's user into A.
  const row = known(probe, joining ? "B" : side, table).at(-1)!;
  const take = (link: Link | undefined, from: Row | undefined): Row => (link && from ? Object.fromEntries(link.cols.map((col, i) => [col, from[link.toCols[i]!]!])) : {});
  const swap = joining && side === "A" ? take(toOwner, first(twins, "A", model.owner.name)) : take(toUser, first(twins, "A", model.users.name));
  const free = [
    "set local session_replication_role = replica", `delete from ${table.sql} where ${whereKey(table, row)}`, "set local session_replication_role = origin",
  ];
  const insert = (values: Row): Promise<Try> => {
    const cols = table.columns.filter((c) => !c.generated && values[c.name] != null);
    return attempt(probe, actor, [...setup, ...free],
      `insert into ${table.sql} (${cols.map((c) => quote(c.name)).join(", ")}) overriding system value values (${cols.map((c) => literal(values[c.name]!)).join(", ")})`,
      () => touched(probe, side, [table]).then((rows) => rows.filter((r) => keyOf(table, r) === keyOf(table, values))));
  };
  let result = await insert({ ...row, ...swap });
  if (!result.rows.length && toUser && !joining) {
    const plain = await insert(row);
    if (plain.rows.length) result = plain;
  }
  // An update policy may look only at the row before the change. Then Salon A can hand its own row to Salon B.
  if (!result.rows.length && side === "B" && toOwner) {
    const mine = known(probe, "A", table)[0]!;
    const move = toOwner.cols.map((col) => `${quote(col)} = ${literal(row[col]!)}`).join(", ");
    // With a filter, Postgres also holds the new row against the read policy. Without one it does not.
    for (const filter of [` where ${whereKey(table, mine)}`, ""]) {
      const moved = await attempt(probe, actor, setup, `update ${table.sql} set ${move}${filter}`, () => touched(probe, "B", [table]));
      if (moved.rows.length) { result = moved; break; }
    }
  }
  return result;
}

const who = (probe: Probe, actor: Actor): Pick<Cell, "role" | "user"> => actor === "anon"
  ? { role: "anon", user: "nobody is signed in" }
  : { role: "authenticated", user: `${userOf(probe.model, probe.twins, "A")}, a member of ${probe.model.label} A` };

/** Turns an attempt on B and the same attempt on A's own rows into one answer. */
function judge(probe: Probe, actor: Actor, aimed: Try, own: Try, of: number): Cell {
  const cell = { ...who(probe, actor), setup: aimed.setup, sql: aimed.sql, rows: aimed.rows.slice(0, 5), own: { seen: own.rows.length, of } };
  const said = aimed.error ? `Postgres refused: ${aimed.error}.` : "The statement ran and touched no row of the other side.";
  if (aimed.rows.length) return { ...cell, state: "reached", reason: aimed.note ?? "" };
  if (own.rows.length) return { ...cell, state: "apart", reason: said };
  if (own.error && !own.denied) return { ...cell, state: "unchecked", reason: `${probe.model.label} A cannot do this to its own row either, because of an error: ${own.error}.` };
  return { ...cell, state: "nobody", reason: `${said} ${probe.model.label} A cannot do it to its own row either.` };
}

export async function probeTable(probe: Probe, table: Table): Promise<ObjectResult["cells"]> {
  const cells: ObjectResult["cells"] = {};
  const own: Partial<Record<Op, Try>> = {};
  for (const [actor, op] of GRID) {
    if (op === "add" && table === probe.model.owner) {
      cells[`${actor}.${op}`] = blank("none", `A new ${probe.model.label.toLowerCase()} belongs to whoever adds it.`);
      continue;
    }
    const of = op === "read" ? known(probe, "A", table).length : 1;
    own[op] ??= await tryTable(probe, table, "member", op, "A");
    let aimed = await tryTable(probe, table, actor, op, "B");
    if (actor === "anon" && op === "change" && !aimed.rows.length) {
      for (const more of ["delete", "add"] as const) {
        const next = more === "add" && table === probe.model.owner ? aimed : await tryTable(probe, table, actor, more, "B");
        if (next.rows.length) { aimed = next; break; }
      }
    }
    const cell = judge(probe, actor, aimed, own[op], of);
    if (cell.own) cell.own.seen = Math.min(cell.own.seen, of);
    cells[`${actor}.${op}`] = cell;
  }
  return cells;
}

export async function probeView(probe: Probe, view: Table): Promise<ObjectResult["cells"]> {
  const cells: ObjectResult["cells"] = {};
  const all = await probe.pg.rows(`select * from ${view.sql}`).catch((error: Error) => { if (error instanceof EngineDied) throw error; return []; });
  const tells = all.some((row) => belongs(probe, row, "B"));
  const of = all.filter((row) => belongs(probe, row, "A")).length;
  const written = new Map<string, string>([["change", `update ${view.sql} set ${assignment(view)}`], ["delete", `delete from ${view.sql}`]]);
  for (const [actor, op] of GRID) {
    const key = `${actor}.${op}`;
    if (op !== "read" && !(view.updatable & (op === "change" ? 4 : op === "add" ? 8 : 16))) { cells[key] = blank("none", "Postgres cannot write through this view."); continue; }
    if (op === "add") { cells[key] = blank("unchecked", "Adding rows through a view is not tried."); continue; }
    if (!tells) { cells[key] = blank("unchecked", "No column of this view tells whose row it is."); continue; }
    const run = (side: Side, as: Actor): Promise<Try> => op === "read"
      ? attempt(probe, as, [], `select * from ${view.sql}`, (rows) => rows.filter((row) => belongs(probe, row, side)))
      : attempt(probe, as, [], written.get(op)!, () => touched(probe, side));
    cells[key] = judge(probe, actor, await run("B", actor), await run("A", "member"), op === "read" ? of : 1);
  }
  return cells;
}

/** Arguments that a curious caller would try: everything, nothing, and the other customer's own values. */
function candidates(probe: Probe, arg: Func["args"][number], side: Side): string[] | null {
  const rows = [...probe.twins.rows[side]];
  const plain = arg.name.replace(/^_|^p_|^in_/i, "").toLowerCase();
  if (/^(uuid|integer|bigint|smallint)$/.test(arg.type)) {
    const hits = rows.flatMap(([name, list]) => {
      const table = probe.model.tables.get(name)!;
      const key = table.key.length === 1 ? table.columns.find((c) => c.name === table.key[0]) : undefined;
      if (key?.base !== arg.type || !list[0]) return [];
      const stem = plain.replace(/_?id$/, "");
      return [{ value: list[0][key.name]!, rank: stem && name.includes(stem) ? 0 : table === probe.model.owner ? 1 : 2 }];
    }).sort((x, y) => x.rank - y.rank).map((hit) => hit.value);
    return arg.type === "uuid" ? hits : [...hits, "100"];
  }
  if (/^(text|character varying|citext)$/.test(arg.type)) {
    const same = rows.flatMap(([, list]) => (list[0]?.[plain] ? [list[0][plain]!] : []));
    return ["", "%", ...new Set(same), ...[...probe.marks[side]].filter((mark) => mark.includes("@")).slice(0, 2)];
  }
  if (arg.type === "boolean") return ["true", "false"];
  if (/^(date|timestamp)/.test(arg.type)) return ["2000-01-01", "2099-01-01"];
  if (/^jsonb?$/.test(arg.type)) return ["{}"];
  if (arg.type === "numeric") return ["1"];
  return null;
}

export async function probeFunction(probe: Probe, func: Func): Promise<ObjectResult["cells"]> {
  const calls = (side: Side): string[] | null => {
    let lists: string[][] = [[]];
    for (const arg of func.args) {
      const values = candidates(probe, arg, side);
      if (!values?.length) return null;
      lists = lists.flatMap((list) => values.map((value) => [...list, `${literal(value)}::${arg.type}`])).slice(0, CALLS);
    }
    return lists.map((list) => `select * from ${func.sql}(${list.join(", ")})`);
  };
  const cells: ObjectResult["cells"] = Object.fromEntries(GRID.map(([actor, op]) => [`${actor}.${op}`, blank("none", "A function is called, not added to.")]));
  const ops = func.volatile ? (["read", "change"] as const) : (["read"] as const);
  const aimed = calls("B");
  const mine = calls("A");
  if (!aimed || !mine) {
    for (const actor of ["anon", "member"]) for (const op of ops) cells[`${actor}.${op}`] = blank("unchecked", `No value could be made up for the arguments of ${func.signature}.`);
    return cells;
  }
  const best = async (actor: Actor, side: Side, list: string[], op: "read" | "change"): Promise<Try> => {
    let last: Try | undefined;
    for (const sql of list) {
      const result = await attempt(probe, actor, [], sql, (rows) => op === "read"
        // An argument handed back is not a row, unless something else of that customer comes with it.
        ? rows.filter((row) => belongs(probe, Object.fromEntries(Object.entries(row).filter(([, v]) => v === null || !sql.includes(`'${v}'`))), side))
        : touched(probe, side));
      if (result.rows.length || result.denied) return result;
      if (!last || last.error) last = result;
    }
    return last!;
  };
  for (const op of ops) {
    const own = await best("member", "A", mine, op);
    for (const actor of ["anon", "member"] as const) {
      const cell = judge(probe, actor, await best(actor, "B", aimed, op), own, own.rows.length || 1);
      if (cell.state === "nobody") cell.reason = `No customer's row ${op === "read" ? "came back" : "changed"} for anyone, with ${aimed.length} different calls.`;
      cells[`${actor}.${op}`] = cell;
    }
  }
  return cells;
}

/** The table as it stands before anything was tried: nothing is assumed. */
export function emptyObject(kind: ObjectResult["kind"], name: string, reason = NOT_YET, state: State = "unchecked"): ObjectResult {
  return { kind, name, cells: Object.fromEntries(GRID.map(([actor, op]) => [`${actor}.${op}`, blank(state, reason)])), ownerPath: null, asks: false, unfilled: null };
}

export const pathText = (table: Table, path: Link[] | null | undefined): string | null => {
  if (!path) return null;
  let from = table.name;
  return path.map((link) => { const step = `${from}.${link.cols.join(", ")}`; from = link.to; return step; }).concat(from).join(" → ");
};
