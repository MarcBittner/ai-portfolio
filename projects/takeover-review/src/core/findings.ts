import { type Statement, splitSql } from "./load.ts";
import { type Probe, GRID, tryTable } from "./probe.ts";
import { type Found, suggestCodeFix } from "./queries.ts";
import { type Model, type Policy, type Table, ownerOf, quote } from "./tenancy.ts";
import type { Actor, Cell, Files, Finding, ObjectResult, Op, Place, QueryResult } from "./types.ts";

const COMMAND: Record<Op, Policy["cmd"]> = { read: "r", change: "w", add: "a", delete: "d" };
const WORD: Record<Policy["cmd"], string> = { r: "select", w: "update", a: "insert", d: "delete", "*": "all" };
const plain = (name: string): string => name.replace(/^.*\./, "").replaceAll("_", " ");
const list = (words: readonly string[]): string => words.join(", ").replace(/, ([^,]*)$/, " and $1");

const place = (statements: Statement[], pattern: RegExp): Place | null => {
  const found = statements.findLast((statement) => pattern.test(statement.sql));
  return found ? { file: found.file, line: found.line, text: found.sql } : null;
};
const named = (name: string): string => `(?:"?\\w+"?\\.)?"?${name.replace(/^.*\./, "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"?`;

/** What a customer would notice, in words for someone who does not read code. */
function sees(model: Model, cells: [string, Cell][], object: string, through = ""): string {
  const owner = model.label.toLowerCase();
  const can = (actor: Actor): string[] => cells.filter(([key]) => key.startsWith(actor)).map(([key]) => key.split(".")[1]!);
  const verbs = (ops: string[]): string => {
    const seen: string = list(ops.filter((op) => op !== "add").map((op) => (op === "read" ? "see" : op)));
    return [seen && `${seen} the ${object} of every other ${owner}${through}`, ops.includes("add") && `add ${object} in the name of another ${owner}`].filter(Boolean).join(", and ");
  };
  const member = model.owner === model.users ? "Any signed-in user" : `Any signed-in member of one ${owner}`;
  const lines = [can("member").length && `${member} can ${verbs(can("member"))}.`, can("anon").length && `Someone who is not signed in can ${can("anon").includes("read") ? "see" : ""}${can("anon").length > 1 ? " and " : ""}${can("anon").includes("change") ? "change" : ""} them too.`];
  return lines.filter(Boolean).join(" ");
}

/** The app's own rule for "this row is mine", taken from a policy that was just seen to work, or a plain one. */
function ownRule(model: Model, objects: ObjectResult[], table: Table): string {
  const strip = (sql: string, t: Table): string => sql.replace(new RegExp(`^${t.sql.replace(/[."]/g, "\\$&")}\\.`), "");
  const mine = strip(ownerOf(model, table)!, table);
  const votes = new Map<string, number>();
  for (const other of model.tables.values()) {
    const path = model.paths.get(other.name);
    const works = objects.find((o) => o.name === other.name)?.cells["member.read"]?.state === "apart";
    if (!works || path?.length !== 1 || other === model.membership) continue;
    const column = path[0]!.cols[0]!;
    for (const { using } of other.policies) {
      const words: string[] = using?.match(/\w+/g) ?? [];
      if (words.filter((w) => w === column).length !== 1 || other.columns.some((c) => c.name !== column && words.includes(c.name))) continue;
      const rule = using!.replace(new RegExp(`(\\w+\\.)?\\b${column}\\b`), "{owner}");
      votes.set(rule, (votes.get(rule) ?? 0) + 1);
    }
  }
  const best = [...votes].sort((a, b) => b[1] - a[1])[0]?.[0];
  if (best && table !== model.membership) return best.replace("{owner}", () => mine).replace(/^\((.*)\)$/, "$1");
  if (model.owner === model.users) return `${mine} = (select auth.uid())`;
  const { membership } = model;
  const user = membership?.links.find((link) => link.to === model.users.name)?.cols[0];
  const owner = membership?.links.find((link) => link.to === model.owner.name)?.cols[0];
  if (!membership || !user || !owner) return "false";
  if (table === membership) return `${quote(user)} = (select auth.uid())`;
  return `${mine} in (select m.${quote(owner)} from ${membership.sql} m where m.${quote(user)} = (select auth.uid()))`;
}

async function explainTable(probe: Probe, statements: Statement[], objects: ObjectResult[], table: Table, cells: [string, Cell][]): Promise<Pick<Finding, "cause" | "place" | "fix">> {
  const { model } = probe;
  const rule = model.paths.get(table.name) ? ownRule(model, objects, table) : null;
  /** A suggestion is only shown when the same attempts fail with it. */
  const tested = async (text: string, replaces: string): Promise<Finding["fix"]> => {
    const statements = splitSql("", text).map(({ sql }) => sql);
    for (const [key, cell] of cells) {
      const [actor, op] = key.split(".") as [Actor, Op];
      if ((await tryTable(probe, table, actor, op, "B", [...cell.setup.filter((s) => s.startsWith("alter")), ...statements])).rows.length) return null;
    }
    return { kind: "sql", text, replaces, lines: text.split("\n").length };
  };
  const made = place(statements, new RegExp(`^create\\s[^(]*?table\\s+(?:if\\s+not\\s+exists\\s+)?${named(table.name)}`, "i"));
  if (!table.rls) {
    const text = [`alter table ${table.sql} enable row level security;`,
      ...(table.policies.length || !rule ? [] : [`create policy "${table.name}_own_rows" on ${table.sql} for all to authenticated using (${rule}) with check (${rule});`])].join("\n");
    return { cause: "Row level security was never turned on for this table, so the database lets every browser in.", place: made, fix: rule || table.policies.length ? await tested(text, "") : null };
  }
  const guilty = new Set<Policy>();
  for (const [key, cell] of cells) {
    const [actor, asked] = key.split(".") as [Actor, Op];
    const op: Op = /^insert/.test(cell.sql) ? "add" : /^delete/.test(cell.sql) ? "delete" : /^update/.test(cell.sql) ? "change" : asked;
    const role = actor === "anon" ? "anon" : "authenticated";
    const open = table.policies.filter((p) => p.permissive && [COMMAND[op], "*"].includes(p.cmd) && p.roles.some((r) => r === role || r === "public"));
    if (open.length === 1) guilty.add(open[0]!);
    else for (const policy of open) {
      const without = await tryTable(probe, table, actor, asked === "add" ? "add" : op, "B", [...cell.setup.filter((s) => s.startsWith("alter")), `drop policy ${quote(policy.name)} on ${table.sql}`]);
      if (!without.rows.length) guilty.add(policy);
    }
  }
  const found = [...guilty];
  const where = (p: Policy) => place(statements, new RegExp(`^create\\s+policy\\s+"?${p.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"?\\s+on\\s+${named(table.name)}`, "i"));
  const text = found.map((p) => {
    const to = p.roles.filter((r) => r !== "public" && r !== "anon").map(quote).join(", ") || "authenticated";
    const parts = [p.cmd !== "a" && `using (${rule})`, (p.cmd === "a" || p.cmd === "*") && `with check (${rule})`].filter(Boolean).join(" ");
    return `drop policy ${quote(p.name)} on ${table.sql};\ncreate policy ${quote(p.name)} on ${table.sql} for ${WORD[p.cmd]} to ${to} ${parts};`;
  }).join("\n");
  return {
    cause: found.length ? `The ${found.length > 1 ? "policies" : "policy"} ${found.map((p) => `"${p.name}" (${p.cmd === "a" ? `with check ${p.check}` : `using ${p.using}`})`).join(" and ")} let${found.length > 1 ? "" : "s"} the row through.` : "Several policies together let the row through.",
    place: (found[0] && where(found[0])) ?? made,
    fix: rule && text ? await tested(text, found.map((p) => where(p)?.text ?? "").join("\n")) : null,
  };
}

export async function findingsOf(
  probe: Probe, statements: Statement[], objects: ObjectResult[], queries: QueryResult[], found: Found[], files: Files,
): Promise<Finding[]> {
  const { model } = probe;
  const findings: Finding[] = [];
  const order = ["member.read", "member.change", "member.delete", "member.add", ...GRID.map(([a, o]) => `${a}.${o}`)];
  const kinds = ["table", "view", "function"];
  for (const object of [...objects].sort((a, b) => kinds.indexOf(a.kind) - kinds.indexOf(b.kind))) {
    const cells = Object.entries(object.cells).filter(([, cell]) => cell.state === "reached").sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0]));
    if (!cells.length) continue;
    const table = model.tables.get(object.name);
    const func = object.kind === "function" ? model.functions.find((f) => f.name === object.name) : undefined;
    // A view or function that runs with the caller's rights only passes on a hole in the table below it.
    const below = findings.find((f) => f.kind === "table" && (func ? !func.definer && new RegExp(`\\b${f.object}\\b`).test(func.body) : object.kind === "view" && table?.invoker && table.reads.includes(f.object)));
    if (below) { below.ways.push(`through ${object.kind} ${object.name}`); continue; }
    const proof = cells[0]![1];
    const base = {
      id: `${object.kind}:${object.name}`, kind: object.kind, object: object.name, ways: cells.map(([key]) => key), sql: proof.sql, row: proof.rows[0]!,
      ranAs: `role ${proof.role}, user ${proof.user}`, needsDirect: true, sees: sees(model, cells, func ? "records" : plain(object.name), func ? ` by calling ${func.name}()` : ""),
    };
    if (object.kind === "table") findings.push({ ...base, ...await explainTable(probe, statements, objects, table!, cells) });
    else {
      const made = place(statements, new RegExp(`^create\\s[^(]*?(?:view|function)\\s+(?:if\\s+not\\s+exists\\s+)?${named(object.name)}`, "i"));
      const text = func ? (func.definer ? `alter function ${func.signature} security invoker;` : null)
        : table!.kind === "matview" ? `revoke all on ${table!.sql} from anon, authenticated;` : table!.invoker ? null : `alter view ${table!.sql} set (security_invoker = true);`;
      findings.push({
        ...base, place: made, fix: text ? { kind: "sql", text, replaces: "", lines: 1 } : null,
        cause: func ? `The function runs with its owner's rights${func.definer ? " (security definer)" : ""} and does not check who asks.`
          : table!.kind === "matview" ? "A materialized view keeps a copy of the rows, and policies do not apply to it." : "The view runs with its owner's rights, so the policies of the tables below it are not asked.",
      });
    }
  }
  for (const query of queries.filter((q) => q.state === "reached")) {
    const source = found.find((f) => f.file === query.file && f.line === query.line)!;
    const asked = [...new Set(query.values.filter((v) => v.origin === "request").map((v) => v.expression))];
    const fix = suggestCodeFix(probe, source, found, files[query.file]!);
    const verb = /^\s*(update|delete|insert)/i.exec(query.text)?.[1]?.toLowerCase() ?? "see";
    const url = query.file.replace(/^(src\/)?(app|pages)/, "").replace(/\/(route|page)\.\w+$/, "");
    const row = plain(model.tables.get(query.text.match(/\b(?:from|into|update)\s+([\w.]+)/i)?.[1] ?? "")?.name ?? "row");
    findings.push({
      id: `query:${query.id}`, kind: "query", object: query.file, ways: [verb === "see" ? "server.read" : "server.change"], sql: query.sql, row: query.rows[0]!,
      ranAs: "the server's own database user, which policies do not limit", needsDirect: false,
      sees: `${!source.signedIn ? `Anyone who can call ${url}` : `Any signed-in ${model.owner === model.users ? "user" : `member of one ${model.label.toLowerCase()}`}`} can ${verb} ${row} of another ${model.label.toLowerCase()}${asked.length ? ` by sending its ${asked.length > 1 ? "values" : /id\b/i.test(asked[0]!) ? "id" : "value"}${source.signedIn ? ` to ${url}` : ""}` : source.signedIn ? ` at ${url}` : ""}.`,
      cause: asked.length ? `${asked.join(" and ")} ${asked.length > 1 ? "come" : "comes"} from the request, and nothing compares the row with the session.` : "Nothing in the query limits it to the customer who asks.",
      place: { file: query.file, line: query.line, text: query.text },
      fix: fix && { kind: "code", file: query.file, lines: 1, ...fix },
    });
  }
  const weight = (f: Finding): number => (f.ways.some((w) => w.startsWith("anon")) ? 0 : f.ways.some((w) => /change|delete/.test(w)) ? 1 : f.ways.some((w) => /read/.test(w)) ? 2 : 3);
  return findings.sort((a, b) => weight(a) - weight(b));
}
