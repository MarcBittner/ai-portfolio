import { fenceSql, LEDGER, NoMerchantKey, Params, type Target } from "./fence.ts";
import { CLOCK, FUNCTIONS, GRAMMAR, OPERATORS, POSITIONS, TIE_DEPENDENT, TOKEN_SAFE, TYPES, WHY } from "./grammar.ts";
import { checkPolicy, type Catalog, type Policy } from "./policy.ts";
import type { Caller, Node, ProofStatements, SqlParser, Statement } from "./ports.ts";
import { tokenOf, type Blanks } from "./redact.ts";
import { verify } from "./verify.ts";

export type Reason = { code: string; message: string; hint?: string; table?: string; column?: string };
export type Change = { kind: "fence" | "shared" | "token" | "scrub" | "left_out" | "literal"; text: string };
/** Used only by the break-in drill, to show that the comparison catches a guard that forgets something. */
export type PlantedBug = "none" | "subqueries" | "unions";

export type GuardInput = {
  sql: string;
  policy: Policy;
  catalog: Catalog;
  caller: Caller;
  tokenKey: string;
  blanks?: Blanks;
  plantedBug?: PlantedBug;
};
export type Accepted = {
  ok: true;
  /** What runs for the agent. */
  statement: Statement;
  changes: Change[];
  tables: string[];
  /** The same query prepared for the comparison: without its last LIMIT, and without a filter for the twin. */
  proof: Required<ProofStatements>;
  /** Set when ties decide which rows come back, so two correct runs may differ. */
  tieDependent: boolean;
};
export type GuardResult = { ok: false; reasons: Reason[] } | Accepted;

export const MAX_SQL = 4000;
const MAX_JOINED_TEXT = 4;
const MAX_LITERAL = 300;
const MAX_COLUMNS = 60;

type Env = { ctes: ReadonlySet<string>; tokenOk: boolean; inSubquery: boolean; inUnion: boolean };
type Obj = Record<string, unknown>;

const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const names = (v: unknown): string[] => list(v).map((n) => ((n as Obj).String as Obj | undefined)?.sval as string);
const as = (v: unknown, type: string): Obj | null => (isObj(v) && isObj(v[type]) ? (v[type] as Obj) : null);
const columnName = (v: unknown): string | null => {
  const ref = as(v, "ColumnRef");
  return ref ? (names(ref.fields).at(-1) ?? null) : null;
};
const literal = (v: unknown): string | null => {
  const c = as(v, "A_Const");
  return c && isObj(c.sval) ? ((c.sval.sval as string | undefined) ?? "") : null;
};
const text = (value: string): Node => ({ A_Const: { sval: { sval: value } } });
const functionName = (f: Obj): string | null => {
  const n = names(f.funcname);
  return n.length === 1 ? n[0]! : n.length === 2 && n[0] === "pg_catalog" ? n[1]! : null;
};

/** Calls `see` for every typed node, wrapped or not. */
function walk(v: unknown, see: (type: string, node: Obj) => void): void {
  if (Array.isArray(v)) return v.forEach((x) => walk(x, see));
  if (!isObj(v)) return;
  for (const [k, inner] of Object.entries(v)) {
    if (/^[A-Z]/.test(k) && isObj(inner)) see(k, inner);
    walk(inner, see);
  }
}

class Rewriter {
  readonly reasons: Reason[] = [];
  readonly changes: Change[] = [];
  readonly params = new Params();
  tieDependent = false;
  private joinedText = 0;
  private readonly used: Set<string>;
  private readonly blocked = new Map<string, string>();
  private readonly tokens = new Set<string>();
  private readonly mixed = new Set<string>();
  private readonly offered = new Set<string>();
  private readonly closed = new Map<string, Reason>();

  private readonly input: GuardInput;
  private readonly target: Target;
  private readonly parser: SqlParser;

  constructor(input: GuardInput, target: Target, parser: SqlParser, statement: Node) {
    this.input = input;
    this.target = target;
    this.parser = parser;
    const { policy, catalog } = input;
    for (const i of checkPolicy(policy, catalog)) if (i.level === "block" && !this.blocked.has(i.table)) this.blocked.set(i.table, i.message);

    this.used = new Set<string>();
    const outputs: { name: string; from: string }[] = [];
    walk(statement, (type, n) => {
      if (type === "RangeVar" && Object.hasOwn(policy.tables, n.relname as string)) this.used.add(n.relname as string);
      if (type === "ResTarget" && typeof n.name === "string") {
        this.offered.add(n.name);
        const f = as(n.val, "FuncCall");
        const from = columnName(f && TOKEN_SAFE.has(functionName(f) ?? "") && functionName(f) !== "count" ? list(f.args)[0] : n.val);
        if (from) outputs.push({ name: n.name, from });
      }
    });

    const plain = new Set<string>();
    for (const table of this.used)
      for (const column of new Set([...Object.keys(catalog.tables[table]?.columns ?? {}), ...Object.keys(policy.tables[table]!.columns)])) {
        const cls = policy.tables[table]!.columns[column];
        if (cls === "token") this.tokens.add(column);
        else if (cls && cls !== "hide") plain.add(column);
        if (cls && cls !== "hide") this.offered.add(column);
        else
          this.closed.set(column, {
            code: cls ? "column_hidden" : "column_unclassified",
            table,
            column,
            message: cls ? `${table}.${column} is hidden from agents.` : `${table}.${column} exists, but nobody has decided who may see it.`,
            hint: cls ? "Leave the column out." : "Classify the column in the policy, then run the query again.",
          });
      }
    for (const c of this.tokens) if (plain.has(c)) this.mixed.add(c);
    for (let grew = true; grew; ) {
      grew = false;
      for (const o of outputs)
        if (this.tokens.has(o.from) && !this.tokens.has(o.name)) {
          this.tokens.add(o.name);
          grew = true;
        }
    }
  }

  refuse(reason: Reason): void {
    if (!this.reasons.some((r) => r.code === reason.code && r.message === reason.message)) this.reasons.push(reason);
  }

  note(kind: Change["kind"], message: string): void {
    if (!this.changes.some((c) => c.text === message)) this.changes.push({ kind, text: message });
  }

  run(statement: Node): Node {
    return this.any(statement, { ctes: new Set(), tokenOk: false, inSubquery: false, inUnion: false }) as Node;
  }

  private any(v: unknown, env: Env): unknown {
    if (Array.isArray(v)) return v.map((x) => this.any(x, env));
    if (!isObj(v)) return v;
    const keys = Object.keys(v);
    if (keys.length === 0) return v;
    const type = keys[0]!;
    if (keys.length > 1 || !isObj(v[type])) {
      this.refuse({ code: "not_allowed", message: "This part of the query is not on the list of allowed SQL." });
      return v;
    }
    return this.node(type, v[type], env);
  }

  private node(type: string, n: Obj, env: Env): unknown {
    switch (type) {
      case "RangeVar":
        return this.table(n, env);
      case "ColumnRef":
        this.column(n, env);
        break;
      case "A_Expr": {
        const compared = this.compareToken(n);
        if (compared) {
          const inside = { ...env, tokenOk: true };
          return { A_Expr: { ...this.fields(type, { ...compared, lexpr: undefined, rexpr: undefined }, env), lexpr: this.any(compared.lexpr, inside), rexpr: this.any(compared.rexpr, inside) } };
        }
        this.operator(names(n.name));
        break;
      }
      case "FuncCall":
        this.call(n);
        break;
      case "SubLink":
        if (n.operName) this.operator(names(n.operName));
        return { SubLink: this.subLink(n, env) };
      case "TypeName": {
        const t = names(n.names);
        if (!(TYPES.has(t.at(-1)!) && (t.length === 1 || (t.length === 2 && t[0] === "pg_catalog"))))
          this.refuse({ code: "type", message: `The type ${t.join(".")} is not on the list.` });
        break;
      }
      case "A_Const":
        if (JSON.stringify(n).length > MAX_LITERAL) this.refuse({ code: "growth", message: "A text or number in the query is too long." });
        break;
      case "SQLValueFunction":
        if (!CLOCK.has(n.op as string)) this.refuse({ code: "not_allowed", message: WHY[type]! });
        break;
    }
    return { [type]: this.fields(type, n, env) };
  }

  private fields(type: string, n: Obj, env: Env): Obj {
    const allowed = GRAMMAR[type];
    if (!allowed) {
      this.refuse({ code: "not_allowed", message: WHY[type] ?? `${type} is not on the list of allowed SQL.` });
      return n;
    }
    let inner: Env = { ...env, tokenOk: false };
    const out: Obj = {};

    if (type === "SelectStmt") {
      if (list(n.targetList).length > MAX_COLUMNS) this.refuse({ code: "growth", message: `One SELECT may return ${MAX_COLUMNS} columns.` });
      if (n.limitCount || n.limitOffset || (Array.isArray(n.distinctClause) && Object.keys(n.distinctClause[0] ?? {}).length)) this.tieDependent = true;
      if (isObj(n.withClause)) {
        const done = this.withClause(n.withClause, inner);
        out.withClause = done.clause;
        inner = { ...inner, ctes: done.ctes };
      }
    }

    for (const [field, value] of Object.entries(n)) {
      if (POSITIONS.has(field) || field in out) continue;
      const kind = Object.hasOwn(allowed, field) ? allowed[field]! : null;
      if (!kind) {
        const renames = field === "colnames" || field === "aliascolnames";
        this.refuse(
          renames
            ? { code: "column_rename", message: "Column lists after an alias would hide which column is which.", hint: "Rename with AS in the SELECT list." }
            : { code: "not_allowed", message: WHY[`${type}.${field}`] ?? `${type}.${field} is not on the list of allowed SQL.` },
        );
        continue;
      }
      let next = inner;
      if (this.keepsTokens(type, field, n)) next = { ...next, tokenOk: true };
      if (type === "SelectStmt" && field === "rarg") next = { ...next, inUnion: true };
      if (type === "JoinExpr" && field === "usingClause") names(value).forEach((c) => this.columnByName(c));
      out[field] = kind === "=" ? value : kind === "*" ? this.any(value, next) : this.fields(kind, value as Obj, next);
      if (kind === "TypeName") this.node("TypeName", value as Obj, next);
    }
    return out;
  }

  private keepsTokens(type: string, field: string, n: Obj): boolean {
    const spot = `${type}.${field}`;
    if (spot === "FuncCall.args") return TOKEN_SAFE.has(functionName(n) ?? "");
    return ["ResTarget.val", "SortBy.node", "SelectStmt.groupClause", "SelectStmt.distinctClause", "GroupingSet.content", "WindowDef.partitionClause", "NullTest.arg"].includes(spot);
  }

  private withClause(clause: Obj, env: Env): { clause: Obj; ctes: Set<string> } {
    if (clause.recursive) this.refuse({ code: "recursion", message: "Recursive queries can run without end." });
    const ctes = new Set(env.ctes);
    const done = list(clause.ctes).map((c) => {
      const cte = as(c, "CommonTableExpr")!;
      const name = cte.ctename as string;
      // The body may still mean the real table, so a shared name is refused, not resolved.
      if (Object.hasOwn(this.input.policy.tables, name) || Object.hasOwn(this.input.catalog.tables, name))
        this.refuse({ code: "cte_shadows_table", message: `WITH ${name} takes the name of a real table.`, hint: "Give the WITH query another name." });
      const body = this.node("CommonTableExpr", cte, { ...env, ctes: new Set(ctes) });
      ctes.add(name);
      return body;
    });
    return { clause: { ctes: done }, ctes };
  }

  private table(n: Obj, env: Env): unknown {
    const name = n.relname as string;
    if (n.catalogname || (n.schemaname && n.schemaname !== "ledger")) {
      this.refuse({ code: "other_schema", message: `${[n.catalogname, n.schemaname, name].filter(Boolean).join(".")} is outside the schema agents may read.` });
      return { RangeVar: n };
    }
    if (!n.schemaname && env.ctes.has(name)) return { RangeVar: this.fields("RangeVar", n, env) };
    if (!Object.hasOwn(this.input.policy.tables, name)) {
      this.refuse({
        code: "unknown_table",
        table: name,
        message: `No policy covers ${name}, so it does not exist for an agent.`,
        hint: `Tables with a policy: ${Object.keys(this.input.policy.tables).join(", ")}.`,
      });
      return { RangeVar: n };
    }
    const why = this.blocked.get(name);
    if (why) {
      this.refuse({ code: "policy_blocked", table: name, message: `${name} is closed until its policy is fixed. ${why}` });
      return { RangeVar: n };
    }
    this.fields("RangeVar", n, env);

    const { policy, caller, tokenKey, catalog, plantedBug } = this.input;
    const forgotten = (plantedBug === "subqueries" && env.inSubquery) || (plantedBug === "unions" && env.inUnion);
    let sql: string;
    try {
      sql = fenceSql(name, policy, caller, tokenKey, forgotten ? { ...this.target, filter: false } : this.target, this.params);
    } catch (e) {
      if (!(e instanceof NoMerchantKey)) throw e;
      this.refuse({ code: "no_merchant_key", table: name, message: `${e.message} has no merchant key, so a caller limited to some merchants may not read it.` });
      return { RangeVar: n };
    }
    const t = policy.tables[name]!;
    if (t.scope.kind === "shared") this.note("shared", `${name}: reference data, the same for everyone.`);
    else
      this.note(
        "fence",
        `${name}: only rows of ${caller.name}${t.scope.kind === "via" ? `, found through ${name}.${t.scope.column} because the table has no platform column` : ""}.`,
      );
    for (const c of new Set([...Object.keys(catalog.tables[name]!.columns), ...Object.keys(t.columns)])) {
      const cls = t.columns[c];
      if (cls === "token") this.note("token", `${name}.${c}: replaced by a token. The same value gets the same token.`);
      if (cls === "scrub") this.note("scrub", `${name}.${c}: emails, phone and account numbers cut out of the text.`);
      if (!cls) this.note("left_out", `${name}.${c}: left out, because nobody has classified it.`);
    }
    return { RangeSubselect: { subquery: this.parser.parse(sql)[0], alias: n.alias ?? { aliasname: name } } };
  }

  private column(n: Obj, env: Env): void {
    const parts = list(n.fields);
    if (parts.length > 2) this.refuse({ code: "other_schema", message: "Write columns as table.column." });
    const name = columnName({ ColumnRef: n });
    if (!name) return;
    this.columnByName(name);
    if (this.tokens.has(name) && !env.tokenOk)
      this.refuse({
        code: "token_misuse",
        column: name,
        message: `${name} reaches the agent as a token, so this step would work on the token and give a wrong answer.`,
        hint: "Tokens can be selected, counted, grouped, sorted, and compared with = or IN.",
      });
  }

  private columnByName(name: string): void {
    const closed = this.closed.get(name);
    if (closed && !this.offered.has(name)) this.refuse(closed);
    if (this.mixed.has(name))
      this.refuse({ code: "mixed_class", column: name, message: `${name} is a token in one table of this query and plain in another.`, hint: "Query the tables separately, or give the column one class." });
  }

  /** lower(email) counts as email: tokens ignore case already. */
  private asToken(v: unknown): Node | null {
    const f = as(v, "FuncCall");
    const inner = f && functionName(f) === "lower" && list(f.args).length === 1 ? list(f.args)[0] : v;
    const name = columnName(inner);
    return name && this.tokens.has(name) ? (inner as Node) : null;
  }

  private compareToken(n: Obj): Obj | null {
    const left = this.asToken(n.lexpr);
    const right = this.asToken(n.rexpr);
    if (!left && !right) return null;
    const op = names(n.name).join(".");
    const kinds = ["AEXPR_OP", "AEXPR_IN", "AEXPR_DISTINCT", "AEXPR_NOT_DISTINCT"];
    if (!kinds.includes(n.kind as string) || (op !== "=" && op !== "<>")) return null;
    const side = (v: unknown): Node | null => {
      const value = literal(v);
      if (value === null) return this.asToken(v);
      this.note("literal", "The name or email in the condition was replaced by its token, so it is not in the SQL that runs.");
      return text(tokenOf(this.input.tokenKey, value));
    };
    if (n.kind === "AEXPR_IN") {
      const items = list(as(n.rexpr, "List")?.items).map(side);
      return left && items.every(Boolean) ? { ...n, lexpr: left, rexpr: { List: { items } } } : null;
    }
    const lexpr = side(n.lexpr);
    const rexpr = side(n.rexpr);
    return lexpr && rexpr ? { ...n, lexpr, rexpr } : null;
  }

  private operator(op: string[]): void {
    if (op.length !== 1 || !op[0]!.split(" ").every((w) => w === "NOT" || OPERATORS.has(w)))
      this.refuse({ code: "operator", message: `The operator ${op.join(".")} is not on the list.`, ...(op[0]?.includes("~") ? { hint: "Use LIKE." } : {}) });
    if (op[0] === "||") this.countJoinedText(1);
  }

  private countJoinedText(by: number): void {
    this.joinedText += by;
    if (this.joinedText > MAX_JOINED_TEXT)
      this.refuse({ code: "growth", message: `More than ${MAX_JOINED_TEXT} text joins can grow a value until the database runs out of memory.` });
  }

  private call(n: Obj): void {
    const name = functionName(n);
    if (!name || !FUNCTIONS.has(name)) {
      this.refuse({ code: "function", message: `The function ${names(n.funcname).join(".")} is not on the list.`, hint: "Only plain counting, text and date functions are." });
      return;
    }
    if (TIE_DEPENDENT.has(name)) this.tieDependent = true;
    if (name === "concat") this.countJoinedText(list(n.args).length - 1);
  }

  private subLink(n: Obj, env: Env): Obj {
    const test = this.asToken(n.testexpr);
    const first = as(list(as(n.subselect, "SelectStmt")?.targetList)[0], "ResTarget")?.val;
    const tokensOnBothSides = test && !n.operName && this.asToken(first);
    const out = this.fields("SubLink", { ...n, testexpr: undefined }, { ...env, inSubquery: true });
    delete out.testexpr;
    if (n.testexpr) out.testexpr = this.any(tokensOnBothSides ? test : n.testexpr, { ...env, tokenOk: Boolean(tokensOnBothSides) });
    return out;
  }
}

function fillBlanks(v: unknown, blanks: Blanks): unknown {
  if (Array.isArray(v)) return v.map((x) => fillBlanks(x, blanks));
  if (!isObj(v)) return v;
  const value = literal(v);
  if (value !== null && Object.hasOwn(blanks, value)) return text(blanks[value]!);
  return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fillBlanks(x, blanks)]));
}

function openBlank(v: unknown): string | null {
  let found: string | null = null;
  walk(v, (type, n) => {
    if (type === "A_Const") found ??= /\{\{email_\d+\}\}/.exec(literal({ A_Const: n }) ?? "")?.[0] ?? null;
  });
  return found;
}

function withoutSchema(v: unknown): unknown {
  if (Array.isArray(v)) return v.map(withoutSchema);
  if (!isObj(v)) return v;
  return Object.fromEntries(Object.entries(v).flatMap(([k, x]) => (k === "schemaname" ? [] : [[k, withoutSchema(x)]])));
}

function withoutLimit(statement: Node): Node {
  const { limitCount, limitOffset, ...rest } = statement.SelectStmt as Obj;
  return limitCount || limitOffset ? { SelectStmt: { ...rest, limitOption: "LIMIT_OPTION_DEFAULT" } } : statement;
}

export function guard(input: GuardInput, parser: SqlParser): GuardResult {
  const no = (reason: Reason): GuardResult => ({ ok: false, reasons: [reason] });
  if (input.sql.length > MAX_SQL) return no({ code: "too_long", message: `The query is longer than ${MAX_SQL} characters.` });

  let statements: Node[];
  try {
    statements = parser.parse(input.sql);
  } catch (e) {
    return no({ code: "syntax", message: `PostgreSQL cannot read this: ${e instanceof Error ? e.message : "syntax error"}.` });
  }
  if (statements.length !== 1 || !isObj(statements[0]!.SelectStmt))
    return no({ code: "not_one_select", message: "An agent may send exactly one SELECT.", hint: "Send one SELECT and nothing else." });

  const twin: Target = { schema: input.caller.twin, filter: false };
  try {
    const original = fillBlanks(statements[0], input.blanks ?? {}) as Node;
    const blank = openBlank(original);
    if (blank)
      return no({ code: "blank", message: `${blank} stands for an address that was taken out of the question, so this query would find nothing.`, hint: "Write the address in its place, or press Ask the agent." });
    const unlimited = withoutLimit(original);
    const main = new Rewriter(input, LEDGER, parser, original);
    const rewritten = main.run(original);
    if (main.reasons.length) return { ok: false, reasons: main.reasons };

    const print = (r: Rewriter, tree: Node): Statement => ({ sql: parser.print(tree), params: r.params.values });
    const statement = print(main, rewritten);
    if (!input.plantedBug || input.plantedBug === "none") {
      const problem = verify(statement.sql, rewritten, input, parser);
      if (problem) return no({ code: "recheck", message: `The rewritten query failed its second check: ${problem}` });
    }

    const fenced = new Rewriter(input, LEDGER, parser, unlimited);
    const alone = new Rewriter({ ...input, plantedBug: "none" }, twin, parser, unlimited);
    const proof = {
      fenced: print(fenced, fenced.run(unlimited)),
      twin: print(alone, alone.run(unlimited)),
      written: {
        all: { sql: parser.print(withoutSchema(original) as Node), params: [] },
        unlimited: { sql: parser.print(withoutSchema(unlimited) as Node), params: [] },
      },
    };
    const tables = [...new Set(main.changes.filter((c) => c.kind === "fence" || c.kind === "shared").map((c) => c.text.split(":")[0]!))];
    return { ok: true, statement, changes: main.changes, tables, proof, tieDependent: fenced.tieDependent };
  } catch (e) {
    // Whatever goes wrong while rewriting, the query does not run.
    return no({ code: "recheck", message: `The query could not be rewritten safely (${e instanceof RangeError ? "nested too deep" : "unexpected form"}).` });
  }
}
