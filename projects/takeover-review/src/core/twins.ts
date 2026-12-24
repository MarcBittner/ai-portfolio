import { EngineDied, type Pg, type PgError } from "./load.ts";
import { type Column, type Link, type Model, type Table, quote } from "./tenancy.ts";
import type { Options, Row, Side } from "./types.ts";

export const SIDES: Side[] = ["A", "B"];
const ROWS = 3;
const TRIES = 300;

export interface Twins {
  rows: Record<Side, Map<string, Row[]>>;
  unfilled: Map<string, { reason: string; insert: string }>;
  /** The statements that made both customers, for the downloaded test. */
  seed: string[];
}

export const literal = (value: string | null): string => (value === null ? "null" : `'${value.replaceAll("'", "''")}'`);
export const first = (twins: Twins, side: Side, table: string): Row | undefined => twins.rows[side].get(table)?.[0];
export const whereKey = (table: Table, row: Row): string =>
  (table.key.length ? table.key : table.columns.map((c) => c.name))
    .map((col) => (row[col] === null ? `${quote(col)} is null` : `${quote(col)} = ${literal(row[col] ?? null)}`)).join(" and ");
export const userOf = (model: Model, twins: Twins, side: Side): string | null => first(twins, side, model.users.name)?.[model.users.key[0]!] ?? null;
export const ownerId = (model: Model, twins: Twins, side: Side): string | null => first(twins, side, model.owner.name)?.[model.owner.key[0]!] ?? null;

/** What a hosted product puts into the signed token. Apps that keep the customer id there find it under the usual names. */
export function claims(model: Model, user: string | null, owner: string | null): string {
  const tenant = model.owner === model.users ? {} :
    Object.fromEntries([`${model.label.toLowerCase().replaceAll(" ", "_")}_id`, "tenant_id", "org_id"].map((key) => [key, owner]));
  return JSON.stringify({ sub: user, role: "authenticated", aud: "authenticated", ...tenant, app_metadata: tenant });
}

/** One string that matches a simple regular expression. Different seeds give different strings. */
export function fromPattern(source: string, seed: number): string {
  let at = source.startsWith("^") ? 1 : 0;
  let made = 0;
  const range = (from: string, to: string): string[] =>
    Array.from({ length: to.charCodeAt(0) - from.charCodeAt(0) + 1 }, (_, i) => String.fromCharCode(from.charCodeAt(0) + i));
  const escaped = (char: string): string[] => (char === "d" ? range("0", "9") : char === "w" ? range("a", "z") : char === "s" ? [" "] : [char]);
  const klass = (): string[] => {
    const negated = source[at] === "^";
    const chars: string[] = [];
    for (; at < source.length && source[at] !== "]"; at++) {
      if (source[at] === "\\") chars.push(...escaped(source[++at]!));
      else if (source[at + 1] === "-" && source[at + 2] !== "]") { chars.push(...range(source[at]!, source[at + 2]!)); at += 2; }
      else chars.push(source[at]!);
    }
    at++;
    return negated ? [..."abcxyz019"].filter((char) => !chars.includes(char)) : chars;
  };
  const sequence = (): string => {
    let out = "";
    while (at < source.length && source[at] !== ")") {
      const char = source[at++]!;
      if (char === "|") { for (let depth = 0; at < source.length && (depth || source[at] !== ")"); at++) depth += source[at] === "(" ? 1 : source[at] === ")" ? -1 : 0; break; }
      if (char === "$") continue;
      let group: string | null = null;
      let options: string[] = [char];
      if (char === "(") { if (source.startsWith("?:", at)) at += 2; group = sequence(); at++; }
      else if (char === "[") options = klass();
      else if (char === "\\") options = escaped(source[at++]!);
      else if (char === ".") options = ["a"];
      const times = source.slice(at).match(/^(?:\{(\d+)(?:,\d*)?\}|[*+?])\??/);
      if (times) at += times[0].length;
      const count = times ? (times[1] ? Number(times[1]) : times[0][0] === "+" ? 1 : 0) : 1;
      for (let i = 0; i < count; i++) out += group ?? options[(seed + made++) % options.length];
    }
    return out;
  };
  return sequence();
}

/** Values worth trying for a column, the most natural first. Check constraints add what they mention. */
function pool(model: Model, table: Table, column: Column, side: Side, i: number): string[] {
  const s = side === "A" ? 0 : 1;
  const tableNo = [...model.tables.keys()].indexOf(table.name);
  const columnNo = table.columns.indexOf(column);
  const inKey = table.key.includes(column.name);
  const alone = table.uniques.some((u) => u.cols.includes(column.name) && !table.links.some((link) => link.cols.some((col) => u.cols.includes(col))));
  const seed = alone ? s * ROWS + i : i;
  const defs = [...table.checks.filter((check) => check.cols.includes(column.name)), ...(column.domainChecks ?? [])].map((check) => check.def);
  const type = column.base;
  const nil = column.notNull || !defs.length ? [] : [null as unknown as string];

  if (column.labels) return rotate(preferred(model, table, column, column.labels), seed);
  if (type.endsWith("[]")) return ["{}"];
  if (type === "uuid") return [`${side.toLowerCase().repeat(8)}-0000-4000-8${String(columnNo).padStart(3, "0")}-${String(tableNo).padStart(4, "0")}${String(i + 1).padStart(8, "0")}`];
  if (type === "boolean") return ["false", "true", ...nil];
  if (/^(json|jsonb)$/.test(type)) return ["{}", "[]", ...nil];
  if (/^(date|timestamp|time)/.test(type)) {
    const quoted = defs.flatMap(literals);
    if (!column.notNull && !defs.length) return [null as unknown as string]; // "deleted at" and the like stay empty
    if (type.startsWith("time ")) return ["09:00", "10:00", "08:00", ...quoted];
    return ["2026-03-01", "2026-03-02", "2026-02-01", "2099-01-01", "2000-01-01", ...quoted, ...nil];
  }
  if (/^(smallint|integer|bigint|numeric|real|double)/.test(type)) {
    if (inKey || alone) return [String(type === "smallint" ? 7000 + s * 1000 + tableNo * 10 + i : 7_000_000 + s * 100_000 + tableNo * 100 + i), ...numbers(defs, seed)];
    const digits = type.match(/^numeric\((\d+),(\d+)\)/);
    return [...(digits && Number(digits[1]) - Number(digits[2]) < 3 ? ["1"] : [String((i + 1) * 25)]), ...numbers(defs, 0), ...nil];
  }
  const special: Record<string, string> = {
    interval: "1 hour", bytea: "\\x01", inet: "192.0.2.1", cidr: "192.0.2.0/24", daterange: "[2026-03-01,2026-03-02)",
    tstzrange: "[2026-03-01,2026-03-02)", tsrange: "[2026-03-01,2026-03-02)", int4range: "[1,2)", point: "(1,1)", tsvector: "a", xml: "<a/>",
  };
  if (special[type]) return [special[type], ...nil];
  if (!/^(text|character|citext)/.test(type)) return [column.notNull ? "" : (null as unknown as string)];

  const words = column.name.replaceAll("_", " ");
  const natural = /mail/i.test(words) ? `${side.toLowerCase()}${i + 1}@example.test`
    : /url|link|image|photo/i.test(words) ? `https://example.test/${side.toLowerCase()}/${i + 1}`
    : `${model.label} ${side} ${words} ${i + 1}`;
  const room = Number(type.match(/\((\d+)\)/)?.[1] ?? 200);
  const short = [`${side}${i + 1}${table.name}`, `${side}${i}`].map((value) => value.slice(0, room));
  const role = /role/i.test(column.name) && table === model.membership ? ["owner"] : [];
  if (!defs.length) return natural.length <= room ? [...role, natural] : short;
  const patterns = defs.flatMap((def) => [...def.matchAll(/(?<![~!])~\*? '((?:[^']|'')*)'/g)].flatMap((m) => [seed, seed + 7].map((n) => fromPattern(m[1]!.replaceAll("''", "'"), n))));
  const listed = rotate(preferred(model, table, column, defs.flatMap(literals).filter((value) => !patterns.length || !/[\^$[\\]/.test(value))), seed);
  const lengths = defs.filter((def) => /length/.test(def)).flatMap((def) => numbers([def], 0)).map(Number).filter((n) => n > 0 && n < 5000)
    .map((n) => `${side}${i + 1}`.padEnd(n, "x").slice(0, n));
  return [...role, natural, ...patterns, ...listed, ...lengths, ...short, `https://example.test/${side}${i + 1}`, `${side}${i + 1}@example.test`, `+1555010${s}${i}`,
    "abc", "ABC", "a-1", "USD", "US", "en", "#aabbcc", "12345", "1", "UTC", ...nil].map((value) => value?.slice(0, room));
}

const rotate = <T>(list: T[], by: number): T[] => list.map((_, i) => list[(i + by) % list.length]!);
const literals = (def: string): string[] =>
  [...def.matchAll(/(~~\*? )?'((?:[^']|'')*)'/g)].map((m) => (m[1] ? m[2]!.replaceAll("%", "a1").replaceAll("_", "a") : m[2]!).replaceAll("''", "'"));
const numbers = (defs: string[], add: number): string[] => {
  const found = defs.flatMap((def) => [...def.matchAll(/(?<![\w'.])\(?(-?\d+(?:\.\d+)?)\)?/g)].map((m) => Number(m[1])));
  const pairs = found.slice(1).map((n, i) => (n + found[i]!) / 2);
  return [...new Set([...found, ...found.map((n) => n + 1), ...found.map((n) => n - 1), ...pairs, 1, 2, 0, 10, 100, 1000, 0.5, -1])].map((n) => String(n + add));
};
/** Salon A signs in with the strongest role, so that "may do it to its own rows" has a fair chance. */
const preferred = (model: Model, table: Table, column: Column, values: string[]): string[] =>
  table === model.membership && /role|type|level/i.test(column.name)
    ? [...values].sort((a, b) => rank(a) - rank(b)) : values;
const rank = (role: string): number => (/owner/i.test(role) ? 0 : /admin/i.test(role) ? 1 : 2);

class CannotFill extends Error {
  readonly table: string;
  constructor(table: string, reason: string) { super(reason); this.table = table; }
}

export async function makeTwins(pg: Pg, model: Model, options: Options): Promise<Twins> {
  const unfilled: Twins["unfilled"] = new Map();
  const give = (table: Table, reason: string): void => { unfilled.set(table.name, { reason, insert: template(table) }); };
  for (const table of model.tables.values()) {
    const skipped = options.skip[`fill:${table.name}`];
    if (skipped) give(table, skipped);
  }
  for (;;) {
    await pg.rows("begin");
    try {
      const { rows, seed } = await fillAll(pg, model, options, unfilled, give);
      await pg.rows("commit");
      return { rows, unfilled, seed };
    } catch (error) {
      if (error instanceof EngineDied) throw error;
      await pg.rows("rollback");
      // A deferred constraint speaks up only at the end. Leave that table out and start again.
      const name = error instanceof CannotFill ? error.table : (error as PgError).table;
      const table = name && [...model.tables.values()].find((t) => t.name === name || t.name.endsWith(`.${name}`));
      if (!table || unfilled.has(table.name)) throw error;
      give(table, (error as Error).message);
    }
  }
}

function template(table: Table): string {
  const cols = table.columns.filter((c) => !c.generated && (!c.hasDefault || table.key.includes(c.name)) && (c.notNull || table.links.some((l) => l.cols.includes(c.name)) || table.checks.some((k) => k.cols.includes(c.name))));
  return `insert into ${table.sql} (${cols.map((c) => quote(c.name)).join(", ")})\nvalues (${cols.map((c) => `{${c.name}}`).join(", ")})`;
}

async function fillAll(pg: Pg, model: Model, options: Options, unfilled: Twins["unfilled"], give: (table: Table, reason: string) => void) {
  const rows: Twins["rows"] = { A: new Map(), B: new Map() };
  const seed: string[] = [];
  const later: { table: Table; link: Link }[] = [];
  const run = async (sql: string) => { const back = await pg.rows(sql); seed.push(sql); return back; };
  await run("set constraints all deferred");

  const todo = new Set([...model.tables.values()].filter((t) => t.kind === "table" && !unfilled.has(t.name)));
  const notNull = (table: Table, link: Link): boolean => link.cols.every((col) => table.columns.find((c) => c.name === col)?.notNull);
  const open = (table: Table): Link[] => table.links.filter((link) => link.to !== table.name && !rows.A.has(link.to));
  while (todo.size) {
    const list = [...todo];
    const table = list.find((t) => !open(t).length)
      ?? list.find((t) => open(t).every((link) => !notNull(t, link)))
      ?? list.find((t) => open(t).every((link) => !notNull(t, link) || (link.deferrable && !unfilled.has(link.to))));
    if (!table) {
      for (const t of list) {
        const link = open(t).find((l) => notNull(t, l))!;
        give(t, unfilled.has(link.to) ? `It needs a row in ${link.to}, which could not be filled.` : `It needs a row in ${link.to}, which needs a row here first.`);
      }
      break;
    }
    todo.delete(table);
    pg.at(`fill:${table.name}`);
    const single = table === model.owner || table === model.users || table === model.membership;
    try {
      const choice = new Map<string, number>();
      for (const side of SIDES) {
        await run(`select set_config('request.jwt.claims', ${literal(claims(model, userOf(model, { rows } as Twins, side), ownerId(model, { rows } as Twins, side)))}, true)`);
        const made: Row[] = [];
        for (let i = 0; i < (single ? 1 : ROWS); i++) {
          try {
            made.push(await fillRow(pg, model, table, side, i, rows[side], choice, options.inserts[table.name], seed));
          } catch (error) {
            if (error instanceof EngineDied || i === 0) throw error;
            break; // one-to-one tables take a single row
          }
        }
        rows[side].set(table.name, made);
      }
      for (const link of open(table)) if (!notNull(table, link)) later.push({ table, link });
    } catch (error) {
      if (error instanceof EngineDied) throw error;
      rows.A.delete(table.name);
      throw new CannotFill(table.name, (error as Error).message);
    }
  }

  for (const { table, link } of later) {
    for (const side of SIDES) {
      const parents = rows[side].get(link.to);
      for (const [i, row] of (parents?.length ? rows[side].get(table.name) ?? [] : []).entries()) {
        const parent = parents![Math.min(i, parents!.length - 1)]!;
        const set = link.cols.map((col, n) => [col, parent[link.toCols[n]!]!] as const).filter(([col]) => !table.key.includes(col));
        pg.at(`fill:${table.name}`);
        await run(`update ${table.sql} set ${set.map(([col, value]) => `${quote(col)} = ${literal(value)}`).join(", ")} where ${whereKey(table, row)}`)
          .catch((error: Error) => { throw error instanceof EngineDied ? error : new CannotFill(table.name, error.message); });
        Object.assign(row, Object.fromEntries(set));
      }
    }
  }
  await run("set constraints all immediate");
  for (const view of model.tables.values()) if (view.kind === "matview") await run(`refresh materialized view ${view.sql}`);
  return { rows, seed };
}

/** Inserts one row. When a constraint refuses it, moves on to the next value of that constraint's columns. */
async function fillRow(
  pg: Pg, model: Model, table: Table, side: Side, i: number, parents: Map<string, Row[]>, choice: Map<string, number>, own: string | undefined, seed: string[],
): Promise<Row> {
  const linked = new Map<string, string | null>();
  for (const link of table.links) {
    const found = link.to === table.name ? undefined : parents.get(link.to);
    const required = link.cols.every((col) => table.columns.find((c) => c.name === col)!.notNull);
    link.cols.forEach((col, n) => {
      const column = table.columns.find((c) => c.name === col)!;
      const target = model.tables.get(link.to);
      if (!found?.length && !required && column.notNull) return;
      const planned = (): string | null => target && required
        ? pool(model, target, target.columns.find((c) => c.name === link.toCols[n])!, side, target === table ? i : Math.min(i, ROWS - 1))[0]! : null;
      const value = found?.length ? found[Math.min(i, found.length - 1)]![link.toCols[n]!]! : planned();
      // A column can sit in two foreign keys. The one with a real parent wins.
      if (value !== null || !linked.has(col)) linked.set(col, value);
    });
  }
  const pools = new Map(table.columns.filter((c) => !c.generated).map((c) => [c.name, linked.has(c.name) ? [linked.get(c.name)!] : pool(model, table, c, side, i)]));
  const forced = (c: Column): boolean => table.key.includes(c.name) || linked.has(c.name) || choice.has(c.name) ||
    (table === model.membership && /role/i.test(c.name)) || (i > 0 && (c.labels !== null || table.checks.some((k) => k.cols.includes(c.name) && /ARRAY/.test(k.def))));
  const used = () => table.columns.filter((c) => pools.has(c.name) && (!c.hasDefault || forced(c)));
  const value = (name: string): string | null => pools.get(name)![choice.get(name) ?? 0] ?? null;
  const limits = new Map([...table.checks, ...table.uniques].map((k) => [k.name, k.cols]));
  for (const c of table.columns) for (const check of c.domainChecks ?? []) limits.set(check.name, [c.name]);

  const advance = (cols: string[]): boolean => {
    for (const col of cols) {
      const size = linked.has(col) ? 0 : pools.get(col)?.length ?? 0;
      const next = (choice.get(col) ?? 0) + 1;
      if (next < size) { choice.set(col, next); return true; }
      if (size) choice.set(col, 0);
    }
    return false;
  };

  for (let tries = 1; ; tries++) {
    const cols = used();
    const sql = own
      ? own.trim().replace(/;$/, "").replace(/\{(\w+)\}/g, (whole, name: string) => (pools.has(name) ? literal(value(name)) : whole))
      : `insert into ${table.sql} (${cols.map((c) => quote(c.name)).join(", ")}) overriding system value values (${cols.map((c) => literal(value(c.name))).join(", ")})`;
    try {
      const [row] = await pg.savepoint(() => pg.rows(`${sql} returning *`));
      seed.push(sql);
      if (!row) throw new Error("A trigger or rule on the table swallowed the insert.");
      return row;
    } catch (error) {
      if (error instanceof EngineDied) throw error;
      const { code, constraint = "", message } = error as PgError;
      if (code === "23505" && table.key.length && !own) {
        const [there] = await pg.rows(`select * from ${table.sql} where ${table.key.map((k) => `${quote(k)} = ${literal(value(k))}`).join(" and ")}`);
        if (there) return adopt(pg, table, cols.map((c) => c.name), value, seed); // a trigger made the row already
      }
      const known = limits.get(constraint);
      if (own || !known || tries >= TRIES || !advance(known)) {
        const def = [...table.checks, ...table.columns.flatMap((c) => c.domainChecks ?? [])].find((k) => k.name === constraint)?.def;
        throw new Error(`Postgres refused ${tries === 1 ? "the row" : `all ${tries} rows that were tried`}: ${message}${def ? `. The rule is ${def}` : ""}`);
      }
    }
  }
}

async function adopt(pg: Pg, table: Table, cols: string[], value: (col: string) => string | null, seed: string[]): Promise<Row> {
  const where = table.key.map((k) => `${quote(k)} = ${literal(value(k))}`).join(" and ");
  const set = cols.filter((col) => !table.key.includes(col)).map((col) => `${quote(col)} = ${literal(value(col))}`).join(", ");
  if (set) {
    const sql = `update ${table.sql} set ${set} where ${where}`;
    await pg.savepoint(() => pg.rows(sql));
    seed.push(sql);
  }
  return (await pg.rows(`select * from ${table.sql} where ${where}`))[0]!;
}
