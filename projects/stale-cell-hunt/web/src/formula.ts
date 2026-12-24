import type { Use, Value } from "./types";

/** "number", "text" or the name of a table with an arrow in front, for a column that points to a row. */
export type Type = string;

export type Node =
  | { op: "number"; value: number }
  | { op: "text"; value: string }
  | { op: "column"; name: string }
  | { op: "through"; ref: string; name: string }
  | { op: "find"; how: "SUM" | "COUNT" | "FIRST"; table: string; name: string; match: string; equals: string }
  | { op: "if"; test: Node; yes: Node; no: Node }
  | { op: "math"; sign: "+" | "-" | "*" | "/"; left: Node; right: Node; type: Type }
  | { op: "compare"; sign: string; left: Node; right: Node; type: Type };

export interface Columns {
  /** The type of a column, or an error in plain words when it does not exist. */
  typeOf(table: string, column: string): Type;
}

export interface Reader {
  value(table: string, row: number, column: string): Value;
  rowsWhere(table: string, column: string, value: Value): Iterable<number>;
}

const TOKEN = /\s*(?:(\d+(?:\.\d+)?)|"([^"]*)"|(\$?[A-Za-z_][A-Za-z0-9_]*)|(<=|>=|<>|[-+*/()=<>,.]))/y;

export function parseFormula(source: string, home: string, columns: Columns): { node: Node; type: Type } {
  const tokens: { kind: "number" | "text" | "word" | "sign"; text: string }[] = [];
  TOKEN.lastIndex = 0;
  let at = 0;
  while (source.slice(at).trim()) {
    TOKEN.lastIndex = at;
    const m = TOKEN.exec(source);
    if (!m) throw new Error(`"${source.slice(at).trim().slice(0, 12)}" is not something a formula can hold.`);
    at = TOKEN.lastIndex;
    if (m[1] !== undefined) tokens.push({ kind: "number", text: m[1] });
    else if (m[2] !== undefined) tokens.push({ kind: "text", text: m[2] });
    else if (m[3] !== undefined) tokens.push({ kind: "word", text: m[3] });
    else tokens.push({ kind: "sign", text: m[4]! });
  }
  let i = 0;
  let depth = 0;
  const peek = () => tokens[i]?.text;
  const isSign = (s: string) => tokens[i]?.kind === "sign" && tokens[i]!.text === s;
  const take = (text: string) => {
    if (tokens[i]?.kind === "text" || peek()?.toUpperCase() !== text) {
      throw new Error(`Expected ${text} ${peek() === undefined ? "at the end" : `before "${peek()}"`}.`);
    }
    i++;
  };
  const word = (what: string) => {
    const t = tokens[i];
    if (t?.kind !== "word") throw new Error(`Expected ${what}${t ? ` instead of "${t.text}"` : " at the end"}.`);
    i++;
    return t.text;
  };
  type Typed = { node: Node; type: Type };
  const number = (x: Typed, sign: string) => {
    if (x.type !== "number") throw new Error(`"${sign}" needs numbers on both sides.`);
    return x.node;
  };

  function compare(): Typed {
    if (++depth > 40) throw new Error("This formula is nested too deep.");
    const left = sum();
    depth--;
    const sign = tokens[i]?.kind === "sign" ? peek()! : "";
    if (!["=", "<>", "<", ">", "<=", ">="].includes(sign)) return left;
    i++;
    const right = sum();
    if (left.type !== right.type || left.type === "yes or no") {
      throw new Error(`"${sign}" compares ${left.type} with ${right.type}.`);
    }
    if (left.type !== "number" && sign !== "=" && sign !== "<>") throw new Error(`"${sign}" needs numbers on both sides.`);
    return { node: { op: "compare", sign, left: left.node, right: right.node, type: left.type }, type: "yes or no" };
  }
  function sum(): Typed {
    let left = product();
    while (isSign("+") || isSign("-")) {
      const sign = tokens[i++]!.text as "+" | "-";
      left = { node: { op: "math", sign, left: number(left, sign), right: number(product(), sign), type: "number" }, type: "number" };
    }
    return left;
  }
  function product(): Typed {
    let left = single();
    while (isSign("*") || isSign("/")) {
      const sign = tokens[i++]!.text as "*" | "/";
      left = { node: { op: "math", sign, left: number(left, sign), right: number(single(), sign), type: "number" }, type: "number" };
    }
    return left;
  }
  function single(): Typed {
    const t = tokens[i++];
    if (!t) throw new Error("The formula stops too early.");
    if (t.kind === "number") return { node: { op: "number", value: Number(t.text) }, type: "number" };
    if (t.kind === "text") return { node: { op: "text", value: t.text }, type: "text" };
    if (t.kind === "sign") {
      if (t.text === "-") {
        if (++depth > 40) throw new Error("This formula is nested too deep.");
        const right = number(single(), "-");
        depth--;
        return { node: { op: "math", sign: "-", left: { op: "number", value: 0 }, right, type: "number" }, type: "number" };
      }
      if (t.text !== "(") throw new Error(`"${t.text}" cannot stand here.`);
      const inner = compare();
      take(")");
      return inner;
    }
    if (t.text.startsWith("$")) {
      const name = t.text.slice(1);
      const type = columns.typeOf(home, name);
      if (!isSign(".")) return { node: { op: "column", name }, type };
      i++;
      if (!type.startsWith("→")) throw new Error(`$${name} is not a reference, so it has no columns of its own.`);
      const far = word("a column name");
      return { node: { op: "through", ref: name, name: far }, type: columns.typeOf(type.slice(1), far) };
    }
    const how = t.text.toUpperCase();
    if (how === "IF") {
      take("(");
      const test = compare();
      if (test.type !== "yes or no") throw new Error("IF needs a comparison first, such as $qty > 10.");
      take(",");
      const yes = compare();
      take(",");
      const no = compare();
      take(")");
      if (yes.type !== no.type || yes.type === "yes or no") throw new Error("Both answers of IF must be numbers, or both text.");
      return { node: { op: "if", test: test.node, yes: yes.node, no: no.node }, type: yes.type };
    }
    if (how === "SUM" || how === "COUNT" || how === "FIRST") {
      take("(");
      const table = word("a table name");
      let name = "id";
      let type: Type = "number";
      if (how !== "COUNT") {
        take(".");
        name = word("a column name");
        type = columns.typeOf(table, name);
        if (how === "SUM" && type !== "number") throw new Error(`SUM needs numbers, and ${table}.${name} holds ${type}.`);
      }
      take("WHERE");
      const match = word("a column name");
      const left = columns.typeOf(table, match);
      take("=");
      const key = word("$id or a column of this row");
      if (!key.startsWith("$")) throw new Error(`Write $${key} for the value of this row.`);
      const equals = key.slice(1);
      const right = columns.typeOf(home, equals);
      if (left !== right) throw new Error(`${table}.${match} holds ${left}, and $${equals} is ${right}. They can never match.`);
      take(")");
      return { node: { op: "find", how, table, name, match, equals }, type };
    }
    throw new Error(`"${t.text}" is not known. Columns of this row start with $, and the functions are SUM, COUNT, FIRST and IF.`);
  }

  const out = compare();
  if (i < tokens.length) throw new Error(`"${peek()}" is left over at the end.`);
  if (out.type === "yes or no") throw new Error("A comparison belongs inside IF.");
  return out;
}

/** Which columns a formula reads, and how the cell that holds it can be found from there. */
export function reads(node: Node, table: string, column: string, refTable: (ref: string) => string): { from: string; name: string; use: Use }[] {
  const own = (name: string) => ({ from: table, name, use: { kind: "same row", table, column } as Use });
  const down = (n: Node) => reads(n, table, column, refTable);
  switch (node.op) {
    case "number":
    case "text":
      return [];
    case "column":
      return node.name === "id" ? [] : [own(node.name)];
    case "through":
      return [own(node.ref), ...(node.name === "id" ? [] : [{ from: refTable(node.ref), name: node.name, use: { kind: "reference", table, column, through: node.ref } as Use }])];
    case "find": {
      const use: Use = { kind: "lookup", table, column, match: node.match, equals: node.equals };
      const names = [...new Set([node.name, node.match])].filter((n) => n !== "id");
      return [...(node.equals === "id" ? [] : [own(node.equals)]), ...names.map((name) => ({ from: node.table, name, use }))];
    }
    case "if":
      return [...down(node.test), ...down(node.yes), ...down(node.no)];
    default:
      return [...down(node.left), ...down(node.right)];
  }
}

export function evaluate(node: Node, table: string, row: number, refTable: (ref: string) => string, sheet: Reader): Value {
  const go = (n: Node): Value => evaluate(n, table, row, refTable, sheet);
  const num = (n: Node) => (go(n) as number | null) ?? 0;
  switch (node.op) {
    case "number":
    case "text":
      return node.value;
    case "column":
      return sheet.value(table, row, node.name);
    case "through": {
      const to = sheet.value(table, row, node.ref);
      return to === null ? null : sheet.value(refTable(node.ref), to as number, node.name);
    }
    case "find": {
      const rows = sheet.rowsWhere(node.table, node.match, sheet.value(table, row, node.equals));
      if (node.how === "FIRST") {
        let first = Infinity;
        for (const r of rows) first = Math.min(first, r);
        return first === Infinity ? null : sheet.value(node.table, first, node.name);
      }
      let total = 0;
      for (const r of rows) total += node.how === "COUNT" ? 1 : ((sheet.value(node.table, r, node.name) as number | null) ?? 0);
      return total;
    }
    case "if":
      return go(node.test) ? go(node.yes) : go(node.no);
    case "math": {
      const a = num(node.left);
      const b = num(node.right);
      if (node.sign === "/") return b === 0 ? null : a / b;
      return node.sign === "+" ? a + b : node.sign === "-" ? a - b : a * b;
    }
    case "compare": {
      const blank = node.type === "number" ? 0 : node.type === "text" ? "" : -1;
      const a = go(node.left) ?? blank;
      const b = go(node.right) ?? blank;
      const yes = { "=": a === b, "<>": a !== b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b }[node.sign];
      return yes ? 1 : 0;
    }
  }
}

const q = (name: string) => `"${name}"`;

/** The same formula for SQLite. `o` is the row that holds the formula. */
export function toSql(node: Node, refTable: (ref: string) => string): string {
  const go = (n: Node) => toSql(n, refTable);
  const plain = (n: Node) => (n.op === "number" ? go(n) : `COALESCE(${go(n)}, 0)`);
  switch (node.op) {
    case "number":
      return Number.isInteger(node.value) ? `${node.value}.0` : String(node.value);
    case "text":
      return `'${node.value.replaceAll("'", "''")}'`;
    case "column":
      return `o.${q(node.name)}`;
    case "through":
      return `(SELECT r.${q(node.name)} FROM ${q(refTable(node.ref))} r WHERE r.id = o.${q(node.ref)})`;
    case "find": {
      const from = `FROM ${q(node.table)} t WHERE t.${q(node.match)} = o.${q(node.equals)}`;
      if (node.how === "COUNT") return `(SELECT COUNT(*) ${from})`;
      if (node.how === "SUM") return `(SELECT COALESCE(SUM(t.${q(node.name)}), 0) ${from})`;
      return `(SELECT t.${q(node.name)} ${from} ORDER BY t.id LIMIT 1)`;
    }
    case "if":
      return `CASE WHEN ${go(node.test)} THEN ${go(node.yes)} ELSE ${go(node.no)} END`;
    case "math":
      return node.sign === "/"
        ? `(${plain(node.left)} / NULLIF(${plain(node.right)}, 0))`
        : `(${plain(node.left)} ${node.sign} ${plain(node.right)})`;
    case "compare": {
      const blank = node.type === "number" ? "0" : node.type === "text" ? "''" : "-1";
      return `(COALESCE(${go(node.left)}, ${blank}) ${node.sign} COALESCE(${go(node.right)}, ${blank}))`;
    }
  }
}
