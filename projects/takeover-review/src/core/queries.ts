import ts from "typescript";
import { EngineDied, type Pg } from "./load.ts";
import { type Probe, belongs, touched } from "./probe.ts";
import { type Sources, lineOf, visit } from "./reach.ts";
import { type Table, ownerOf, quote } from "./tenancy.ts";
import { literal, ownerId, userOf } from "./twins.ts";
import type { Origin, QueryResult, Row, Side, TracedValue } from "./types.ts";

interface Traced { origin: Origin; from: string }
interface Value extends Traced { node: ts.Expression; constant: string | null }
export interface Found { file: string; node: ts.Node; line: number; text: string; values: Value[]; problem: string | null; guard: { line: number; what: string } | null; signedIn: boolean; template: ts.TemplateLiteral | null }

const RANK: Origin[] = ["unknown", "request", "session", "constant"];
const combine = (parts: Traced[]): Traced => [...parts].sort((a, b) => RANK.indexOf(a.origin) - RANK.indexOf(b.origin))[0] ?? { origin: "constant", from: "a fixed value" };
const REQUEST_NAME = /^_?(req|request|ctx|context|params|searchParams|formData|event)$/;
const GUARD_NAME = /^(require|assert|ensure|verify|authori[sz]e|check|can|guard|enforce)[A-Z_]|^(is|has).*(member|owner|access|allowed|permi)/i;
const SQL_START = /^\s*(select|insert|update|delete|with)\b/i;
const ORM = /(^|\.)(prisma|db|tx|database|orm|drizzle)\.((\w+\.)?(find(Many|First|Unique)(OrThrow)?|create|createMany|update|updateMany|upsert|delete|deleteMany|aggregate|groupBy|count)|select|insert)$/;

const calleeName = (call: ts.CallExpression): string => (ts.isPropertyAccessExpression(call.expression) ? call.expression.name.text : call.expression.getText());
const unwrap = (node: ts.Node): ts.Node =>
  ts.isAwaitExpression(node) || ts.isParenthesizedExpression(node) || ts.isAsExpression(node) || ts.isNonNullExpression(node) || ts.isSatisfiesExpression(node) ? unwrap(node.expression) : node;

/** Follows values inside one file. A value that arrives as an argument of a helper is unknown, and stays unknown. */
class Tracer {
  private readonly names = new Map<string, { id: ts.Identifier; scope: ts.Node }[]>();
  private readonly writes = new Map<string, ts.Expression[]>();
  private readonly helpers: Set<string>;
  private readonly serverFile: boolean;
  private readonly route: boolean;

  constructor(source: ts.SourceFile, helpers: string[]) {
    this.helpers = new Set(helpers);
    this.serverFile = /^\s*["']use server["']/.test(source.text);
    this.route = /(^|\/)route\.[jt]s$/.test(source.fileName);
    visit(source, (node) => {
      if ((ts.isVariableDeclaration(node) || ts.isParameter(node) || ts.isBindingElement(node)) && ts.isIdentifier(node.name)) {
        let scope: ts.Node = node.parent;
        while (!ts.isBlock(scope) && !ts.isSourceFile(scope) && !ts.isFunctionLike(scope)) scope = scope.parent;
        this.names.set(node.name.text, [...(this.names.get(node.name.text) ?? []), { id: node.name, scope }]);
      }
      if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken && ts.isIdentifier(node.left)) {
        this.writes.set(node.left.text, [...(this.writes.get(node.left.text) ?? []), node.right]);
      }
    });
  }

  declaration(id: ts.Identifier): ts.VariableDeclaration | ts.ParameterDeclaration | null {
    const inside = (this.names.get(id.text) ?? []).filter(({ scope }) => scope.pos <= id.pos && id.end <= scope.end);
    let node: ts.Node | undefined = inside.sort((a, b) => (a.scope.end - a.scope.pos) - (b.scope.end - b.scope.pos))[0]?.id.parent;
    while (node && !ts.isVariableDeclaration(node) && !ts.isParameter(node)) node = node.parent;
    return node ?? null;
  }

  origin(raw: ts.Node, seen = new Set<ts.Node>()): Traced {
    const node = unwrap(raw);
    const unknown = (from: string): Traced => ({ origin: "unknown", from });
    if (seen.has(node)) return unknown("a loop");
    seen.add(node);
    const next = (child: ts.Node): Traced => this.origin(child, seen);
    if (ts.isLiteralExpression(node) || [ts.SyntaxKind.TrueKeyword, ts.SyntaxKind.FalseKeyword, ts.SyntaxKind.NullKeyword].includes(node.kind)) return { origin: "constant", from: "a fixed value" };
    if (ts.isIdentifier(node)) {
      const found = this.declaration(node);
      if (!found) return unknown(`${node.text}, which is set outside this file's functions`);
      if (ts.isParameter(found)) return this.isRequest(found) ? { origin: "request", from: ts.isIdentifier(found.name) ? found.name.text : node.text } : unknown(`the argument ${node.text} of a function`);
      const sources = [...(found.initializer ? [found.initializer] : []), ...(this.writes.get(node.text) ?? [])];
      return sources.length ? combine(sources.map(next)) : unknown(node.text);
    }
    if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) return next(node.expression);
    if (ts.isTemplateExpression(node)) return combine(node.templateSpans.map((span) => next(span.expression)));
    if (ts.isBinaryExpression(node)) return combine([next(node.left), next(node.right)]);
    if (ts.isConditionalExpression(node)) return combine([next(node.whenTrue), next(node.whenFalse)]);
    if (ts.isNewExpression(node)) return combine((node.arguments ?? []).map(next));
    const query = this.asQuery(node);
    if (query) {
      const parts = query.values.map(next);
      return parts.some((p) => p.origin === "session") && parts.every((p) => p.origin === "session" || p.origin === "constant")
        ? { origin: "session", from: "a row found with the session" } : unknown("the result of an earlier query");
    }
    if (ts.isCallExpression(node)) {
      const name = calleeName(node);
      if (this.isSession(node)) return { origin: "session", from: `${name}()` };
      if (/^(cookies|headers)$/.test(name)) return { origin: "request", from: `${name}()` };
      if (/^(parse|safeParse|parseAsync|safeParseAsync|String|Number|BigInt|Boolean|parseInt|parseFloat|decodeURIComponent)$/.test(name) && node.arguments[0]) return next(node.arguments[0]);
      if (ts.isPropertyAccessExpression(node.expression)) return next(node.expression.expression);
      return unknown(`the function ${name}()`);
    }
    return unknown(node.getText().slice(0, 40));
  }

  isSession(call: ts.CallExpression): boolean {
    return this.helpers.has(calleeName(call));
  }

  private isRequest(param: ts.ParameterDeclaration): boolean {
    const names = ts.isIdentifier(param.name) ? [param.name.text] : param.name.elements.map((e) => (ts.isBindingElement(e) ? (e.propertyName ?? e.name).getText() : ""));
    const fn = param.parent;
    const open = ts.canHaveModifiers(fn) && ts.getModifiers(fn)?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword);
    const action = "body" in fn && fn.body && /^\{\s*["']use server["']/.test(fn.body.getText());
    return names.some((name) => REQUEST_NAME.test(name)) || Boolean(open && (this.serverFile || this.route)) || Boolean(action);
  }

  constant(raw: ts.Node): string | null {
    const node = unwrap(raw);
    if (ts.isStringLiteralLike(node) || ts.isNumericLiteral(node)) return node.text;
    if (node.kind === ts.SyntaxKind.TrueKeyword) return "true";
    if (node.kind === ts.SyntaxKind.FalseKeyword) return "false";
    const init = ts.isIdentifier(node) ? this.declaration(node)?.initializer : undefined;
    return init ? this.constant(init) : null;
  }

  /** SQL written as text: a tagged template, or a call of .query(text, values). */
  asQuery(node: ts.Node): { text: string; values: ts.Expression[]; problem: string | null; template: ts.TemplateLiteral | null } | null {
    if (ts.isTaggedTemplateExpression(node) && /(^|\.)(sql|\$queryRaw|\$executeRaw)$/.test(node.tag.getText())) {
      const { template } = node;
      if (ts.isNoSubstitutionTemplateLiteral(template)) return { text: template.text, values: [], problem: null, template };
      const values = template.templateSpans.map((span) => span.expression);
      const parts = values.some((value) => { const v = unwrap(value); return (ts.isTaggedTemplateExpression(v) || (ts.isCallExpression(v) && /^sql\b/.test(v.expression.getText()))); });
      return { text: template.head.text + template.templateSpans.map((span, i) => `$${i + 1}${span.literal.text}`).join(""), values, problem: parts ? "The SQL is put together from parts." : null, template };
    }
    if (!ts.isCallExpression(node) || !/^(query|unsafe|\$queryRawUnsafe)$/.test(calleeName(node)) || !node.arguments[0]) return null;
    const [first, second] = node.arguments;
    const text = this.constant(first!);
    if (text === null) return /\b(select|insert into|update|delete from)\b/i.test(first!.getText()) ? { text: first!.getText(), values: [], problem: "The SQL text is joined from strings, so its values cannot be told apart.", template: null } : null;
    if (!SQL_START.test(text)) return null;
    const list = second && unwrap(second);
    if (list && !ts.isArrayLiteralExpression(list)) return { text, values: [], problem: "Its values are not written as a list next to it.", template: null };
    return { text, values: list ? [...list.elements] : [], problem: null, template: null };
  }

  /** All names under which a value is known in this function, so that a later comparison can be recognised. */
  aliases(raw: ts.Node, out = new Set<string>()): Set<string> {
    const node = unwrap(raw);
    if (ts.isIdentifier(node) && !out.has(node.text) && !REQUEST_NAME.test(node.text)) {
      out.add(node.text);
      const init = this.declaration(node)?.initializer;
      if (init) this.aliases(init, out);
    } else if (ts.isPropertyAccessExpression(node)) out.add(node.getText());
    else if (ts.isCallExpression(node)) for (const arg of node.arguments) this.aliases(arg, out);
    return out;
  }
}

export function findQueries(sources: Sources, reached: Set<string>, helpers: string[]): Found[] {
  const found: Found[] = [];
  for (const [file, source] of sources) {
    if (/\.(test|spec)\.|\.d\.ts$/.test(file)) continue;
    const tracer = new Tracer(source, helpers);
    const here: Found[] = [];
    visit(source, (node) => {
      const base = { file, node, line: lineOf(node), values: [], guard: null, signedIn: false, template: null };
      const query = tracer.asQuery(node);
      if (query && (SQL_START.test(query.text) || query.problem)) {
        const values = query.values.map((value) => ({ node: value, ...tracer.origin(value), constant: tracer.constant(value) }));
        const lost = values.find((v) => v.origin === "unknown" || (v.origin === "constant" && v.constant === null));
        const problem = !reached.has(file) ? "It is in a file that nothing reaches." : query.problem ?? (lost ? `${lost.node.getText()} comes from ${lost.from}, which is not followed.` : null);
        here.push({ ...base, ...query, values, problem });
      } else if (ts.isCallExpression(node)) {
        const callee = node.expression.getText().replace(/\s+/g, "");
        const admin = /(admin|service)\w*(\(\))?\.from$/i.test(callee);
        if (ORM.test(callee) || admin) here.push({ ...base, text: node.getText().slice(0, 200), problem: admin ? "A client with admin rights builds this query." : "A query builder writes this SQL, and its text is not in the code." });
      }
    });
    for (const query of here) Object.assign(query, findGuard(tracer, query, here));
    found.push(...here);
  }
  return found;
}

/** A check in code around the query. The tool cannot prove such a check, so it only says where to look. */
function findGuard(tracer: Tracer, query: Found, all: Found[]): Pick<Found, "guard" | "signedIn"> {
  const asked = query.values.filter((v) => v.origin === "request");
  let scope: ts.Node = query.node;
  let holder: ts.Node = query.node;
  for (let up = query.node.parent; up; up = up.parent) {
    if (ts.isVariableDeclaration(up) && holder === query.node) holder = up;
    if (ts.isFunctionLike(up)) scope = up;
  }
  const names = new Set(asked.flatMap((v) => [...tracer.aliases(v.node)]));
  const results = new Set<string>();
  visit(scope, (node) => {
    if (!ts.isVariableDeclaration(node)) return;
    const uses = node === holder || (node.initializer && mentions(node.initializer, results) && node.pos > query.node.pos);
    if (uses) visit(node.name, (n) => { if (ts.isIdentifier(n)) results.add(n.text); });
  });
  const watched = new Set([...names, ...results]);
  let guard: Found["guard"] = null;
  let signedIn = false;
  visit(scope, (node) => {
    if (ts.isCallExpression(node) && tracer.isSession(node)) signedIn = true;
    if (guard) return;
    if (ts.isBinaryExpression(node) && /^[!=]==?$/.test(node.operatorToken.getText())) {
      for (const [one, two] of [[node.left, node.right], [node.right, node.left]] as const) {
        if (tracer.origin(one).origin === "session" && mentions(two, watched)) guard = { line: lineOf(node), what: "compares it with the session" };
      }
    }
    if (ts.isCallExpression(node) && !tracer.asQuery(node) && GUARD_NAME.test(calleeName(node)) && node.arguments.some((arg) => mentions(arg, watched))) guard = { line: lineOf(node), what: `calls ${calleeName(node)}()` };
    const other = all.find((q) => q.node === node && q !== query);
    const about = !other ? false : other.node.pos < query.node.pos ? other.values.some((v) => v.origin === "request" && mentions(v.node, names))
      : /^\s*(select|with)\b/i.test(other.text) && other.values.some((v) => mentions(v.node, watched));
    if (about && other!.values.some((v) => v.origin === "session")) guard = { line: other!.line, what: "asks the database about it with the session" };
  });
  return { guard, signedIn };
}

const mentions = (node: ts.Node, names: Set<string>): boolean => {
  let hit = false;
  visit(node, (n) => { if ((ts.isIdentifier(n) || ts.isPropertyAccessExpression(n)) && names.has(n.getText())) hit = true; });
  return hit;
};

interface Spot { table: Table; column: string; scope: string; like: boolean; written: boolean }

/** The tables a statement names, with their aliases. */
function tablesIn(probe: Probe, sql: string): { table: Table; scope: string }[] {
  return [...sql.matchAll(/\b(?:from|join|update|into)\s+(?:only\s+)?([\w."]+)(?:\s+(?:as\s+)?(?!(?:where|set|on|join|left|right|inner|cross|full|order|group|limit|values|select|using|returning|for|union)\b)(\w+))?/gi)].flatMap((m) => {
    const table = probe.model.tables.get(m[1]!.replaceAll('"', "").replace(/^public\./, ""));
    return table ? [{ table, scope: m[2] ?? m[1]! }] : [];
  });
}

/** The column that the n-th value is compared with or written to. */
function spotOf(probe: Probe, sql: string, n: number): Spot | null {
  const tables = tablesIn(probe, sql);
  const at = (name: string, like: boolean, written: boolean): Spot | null => {
    const [column, scope] = name.replaceAll('"', "").split(".").reverse();
    const hit = tables.find((t) => (!scope || t.scope === scope || t.table.name === scope) && t.table.columns.some((c) => c.name === column));
    return hit ? { ...hit, column: column!, like, written } : null;
  };
  const near = sql.match(new RegExp(`([\\w."]+)\\)?\\s*(=|<>|!=|[<>]=?|~~\\*?|i?like|in)\\s*(?:any\\s*)?\\(?\\s*(?:[^()]*,\\s*)?\\$${n}(?!\\d)`, "i"));
  const spot = near && at(near[1]!, /like|~/i.test(near[2]!), /^\s*update\b(?:(?!\bwhere\b)[\s\S])*$/i.test(sql.slice(0, near.index)));
  if (spot) return spot;
  const insert = sql.match(/insert\s+into\s+[\w."]+\s*\(([^)]*)\)\s*(?:values\s*\(|select\s)([\s\S]*)/i);
  const place = insert?.[2]!.split(",").findIndex((part) => new RegExp(`\\$${n}(?!\\d)`).test(part)) ?? -1;
  const column = insert?.[1]!.split(",")[place]?.trim();
  return column ? at(column, false, true) : null;
}

function valueFor(probe: Probe, sql: string, value: Value, n: number, type: string, side: Side, i: number): string | null | undefined {
  if (value.origin === "constant") return value.constant;
  const { model, twins } = probe;
  const spot = spotOf(probe, sql, n);
  const row = spot && twins.rows[side].get(spot.table.name)?.[i];
  if (value.origin === "session") {
    const link = spot?.table.links.find((l) => l.cols.includes(spot.column));
    const isKeyOf = (table: Table): boolean => link?.to === table.name || (spot?.table === table && table.key.includes(spot.column));
    const name = value.node.getText().toLowerCase().replaceAll("_", "");
    if (isKeyOf(model.owner) && !/user(\??\.)?id$/.test(name)) return ownerId(model, twins, "A");
    if (isKeyOf(model.users) || /user(\??\.)?id$|sub$/.test(name)) return userOf(model, twins, "A");
    if (name.includes(model.label.toLowerCase().replaceAll(" ", "")) || /(org|tenant|team|workspace|company|account)\w*$/.test(name)) return ownerId(model, twins, "A");
    return row ? row[spot.column] : undefined;
  }
  if (spot?.like) return "%";
  // A plain value that is only stored says nothing about whose row it is, so it must not look like Salon B's.
  const plain = spot?.written && ![spot.table.key, ...spot.table.links.map((l) => l.cols)].some((cols) => cols.includes(spot.column));
  const mine = plain && !spot.table.uniques.some((u) => u.cols.includes(spot.column)) ? twins.rows.A.get(spot.table.name)?.[i]?.[spot.column] : null;
  if (mine != null) return mine;
  if (!plain && row && row[spot.column] != null) return row[spot.column];
  if (new RegExp(`limit\\s+\\$${n}(?!\\d)`, "i").test(sql)) return "100";
  if (new RegExp(`offset\\s+\\$${n}(?!\\d)`, "i").test(sql)) return "0";
  if (type === "uuid") return ownerId(model, twins, side);
  if (/^(integer|bigint|smallint|numeric|double)/.test(type)) return "1";
  return type === "boolean" ? "true" : /^(date|timestamp)/.test(type) ? "2026-03-01" : /^json/.test(type) ? "{}" : type.endsWith("[]") ? "{}" : "x";
}

/** Sign-ins and invitations find a row by something that only the right person should know. Whether that holds is not in the SQL. */
function lookedUpBy(probe: Probe, found: Found): string | null {
  for (const [i, value] of found.values.entries()) {
    const spot = value.origin === "request" ? spotOf(probe, found.text, i + 1) : null;
    if (!spot || spot.written || spot.like || spot.table.key.includes(spot.column) || spot.table.links.some((l) => l.cols.includes(spot.column))) continue;
    if (spot.table === probe.model.users) return `It finds a person by ${spot.column} without a session, as a sign-in does. Read by hand what the caller gets back.`;
    if (/token|secret|hash|api_?key/i.test(spot.column)) return `It finds the row by ${spot.column}. That is meant so if only the right person can know the value. Read it by hand.`;
  }
  return null;
}

const NOWHERE: Record<string, string> = { uuid: "ffffffff-0000-4000-8000-000000000000", integer: "1999999999", bigint: "1999999999" };

export async function runQuery(pg: Pg, probe: Probe, found: Found): Promise<QueryResult> {
  let types: string[] = [];
  const values = (used: (string | null)[]): TracedValue[] => found.values.map((v, i) => ({ expression: v.node.getText(), origin: v.origin, from: v.from, used: used[i] ?? null, type: types[i] ?? "" }));
  const base = { id: `${found.file}:${found.line}`, file: found.file, line: found.line, text: found.text.trim(), sql: "", values: values([]), rows: [] };
  if (found.problem) return { ...base, state: "unread", reason: found.problem };
  try {
    const oids = await pg.paramTypes(found.text);
    types = oids.length ? (await pg.rows(`select format_type(o, null) as t from unnest('{${oids.join(",")}}'::oid[]) with ordinality k(o, n) order by n`)).map((row) => row.t!) : [];
  } catch (error) {
    if (error instanceof EngineDied) throw error;
    return { ...base, state: "unread", reason: `Postgres does not accept it: ${(error as Error).message}.` };
  }

  const writes = /\b(insert\s+into|update|delete\s+from)\b/i.test(found.text);
  const fill = (used: (string | null)[]): string => found.text.replace(/\$(\d+)(?!\d)/g, (_, n: string) => `${literal(used[Number(n) - 1]!)}::${types[Number(n) - 1]}`).trim();
  const run = (sql: string, side: Side): Promise<{ hits: Row[]; rows: Row[] }> => pg.discard(async () => {
    for (const [name, kind] of Object.entries(probe.settings)) await pg.rows(`select set_config('${name}', ${literal(kind === "user" ? userOf(probe.model, probe.twins, "A") : ownerId(probe.model, probe.twins, "A"))}, true)`);
    const rows = await pg.rows(sql);
    return { rows, hits: writes ? await touched(probe, side) : rows.filter((row) => belongs(probe, row, side)) };
  });

  const tryAs = async (side: Side): Promise<{ sql: string; used: (string | null)[]; rows: Row[]; vague: boolean; error?: string }> => {
    let last = { sql: "", used: [] as (string | null)[], rows: [] as Row[], vague: false } as Awaited<ReturnType<typeof tryAs>>;
    for (let i = 0; i < 3; i++) {
      const used = found.values.map((v, n) => valueFor(probe, found.text, v, n + 1, types[n]!, v.origin === "session" ? "A" : side, i));
      if (used.includes(undefined)) return { ...last, error: `It is not clear what ${found.values[used.indexOf(undefined)]!.node.getText()} holds` };
      const ready = used as (string | null)[];
      const sql = fill(ready);
      try {
        const { hits, rows } = await run(sql, side);
        if (hits.length) return { sql, used: ready, rows: hits, vague: false };
        last = { sql, used: ready, rows: [], vague: !writes && rows.some((row) => !belongs(probe, row, "A")) };
        // The columns do not tell whose row it is. If it vanishes for a key that nobody has, the key chose it.
        const elsewhere = ready.map((v, n) => (found.values[n]!.origin === "request" ? NOWHERE[types[n]!] ?? v : v));
        if (last.vague && elsewhere.some((v, n) => v !== ready[n]) && !(await run(fill(elsewhere), side)).rows.length) return { ...last, rows, vague: false };
      } catch (error) {
        if (error instanceof EngineDied) throw error;
        last = { sql, used: ready, rows: [], vague: false, error: (error as Error).message };
      }
    }
    return last;
  };

  const aimed = await tryAs("B");
  const own = await tryAs("A");
  const label = probe.model.label;
  const result = { ...base, sql: aimed.sql, values: values(aimed.used), rows: aimed.rows.slice(0, 5) };
  if (aimed.rows.length && found.guard) return { ...result, rows: [], state: "unchecked", reason: `The query alone reaches ${label} B, but line ${found.guard.line} ${found.guard.what}. Read that line: a check in code is not proven here.` };
  const lookup = aimed.rows.length && !writes && !found.signedIn ? lookedUpBy(probe, found) : null;
  if (lookup) return { ...result, rows: [], state: "unchecked", reason: lookup };
  if (aimed.rows.length) return { ...result, state: "reached", reason: "" };
  if (aimed.vague) return { ...result, state: "unchecked", reason: "It returns a row, but nothing in the row tells whose it is." };
  if (own.rows.length && !found.values.some((v) => v.origin === "request")) return { ...result, state: "apart", reason: `It takes nothing from the request and touched only rows of ${label} A.` };
  if (own.rows.length) return { ...result, state: "apart", reason: `With ${label} B's values it touched no row of ${label} B. With ${label} A's own values it works.` };
  return { ...result, state: "unchecked", reason: own.error ? `It did not run: ${own.error}.` : `It touched no row for either ${label.toLowerCase()}, so nothing is proven.` };
}

/** The same file with the missing comparison added to the query. */
export function suggestCodeFix(probe: Probe, found: Found, all: Found[], text: string): { text: string; replaces: string } | null {
  const n = found.values.findIndex((v) => v.origin === "request");
  const spot = n >= 0 ? spotOf(probe, found.text, n + 1) : null;
  if (!found.template || !spot || /^\s*insert/i.test(found.text)) return null;
  const { model } = probe;
  const word = model.owner === model.users ? "user" : model.label.replace(/ (\w)/g, (_, c: string) => c.toUpperCase()).replace(/^./, (c) => c.toLowerCase());
  const seen = all.flatMap((q) => q.values).filter((v) => v.origin === "session").map((v) => v.node.getText()).filter((name) => name.toLowerCase().replaceAll("_", "").includes(word.toLowerCase()));
  const session = seen[0] ?? `session.${word}Id`;
  let owner = ownerOf(model, spot.table, spot.scope);
  if (!owner) return null;
  if (tablesIn(probe, found.text).length === 1) owner = owner.replace(new RegExp(`^${quote(spot.scope)}\\.`), "");
  const start = found.template.getStart();
  const old = found.template.getText();
  const cut = old.search(/\s+(order\s+by|group\s+by|limit|returning|for\s+update)\b/i);
  const at = cut < 0 ? old.replace(/\s*`$/, "").length : cut;
  const where = old.search(/\bwhere\b/i);
  const head = where >= 0 && /\bor\b/i.test(old.slice(where, at)) ? `${old.slice(0, where + 5)} (${old.slice(where + 5, at).trim()})` : old.slice(0, at);
  const fixed = `${head} ${where >= 0 ? "and" : "where"} ${owner} = \${${session}}${old.slice(at)}`;
  return { text: text.slice(0, start) + fixed + text.slice(start + old.length), replaces: old };
}
