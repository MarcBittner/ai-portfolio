export type Value = string | number | boolean | null;
export type Type = "text" | "number" | "date" | "bool";
export type Table = "employees" | "trainings" | "devices";
export type Csvs = Record<Table | "changes", string>;
export type Row = { id: string; table: Table; fields: Record<string, Value> };
export type Snapshot = {
  date: string;
  employees: Map<string, Row>;
  trainings: Map<string, Row>;
  devices: Map<string, Row>;
  /** Related rows by relation name, then by employee id. */
  many: Record<"reports" | "trainings" | "devices", Map<string, Row[]>>;
};
export type Db = {
  schema: Record<Table, Record<string, Type>>;
  asOf(date: string): Snapshot;
  /** Each value a column holds now or takes through a dated change. */
  values(table: Table, field: string): Set<Value>;
};
export type Loaded = { db: Db | null; errors: string[]; notices: string[] };

export const TABLES: Table[] = ["employees", "trainings", "devices"];
export const RELATIONS: Record<Table, Record<string, { to: Table; many: boolean }>> = {
  employees: {
    manager: { to: "employees", many: false },
    reports: { to: "employees", many: true },
    trainings: { to: "trainings", many: true },
    devices: { to: "devices", many: true },
  },
  trainings: { employee: { to: "employees", many: false } },
  devices: { employee: { to: "employees", many: false } },
};
export const KEYWORDS = new Set(
  "select from where and or not is null in like between exists count coalesce today true false date order by limit group having join distinct as".split(" "),
);

const KNOWN: Record<Table, Record<string, Type>> = {
  employees: {
    id: "text", name: "text", title: "text", department: "text", status: "text", work_state: "text",
    start_date: "date", end_date: "date", manager_since: "date", manager_id: "text",
  },
  trainings: { id: "text", employee_id: "text", course: "text", assigned_on: "date", completed_on: "date" },
  devices: { id: "text", employee_id: "text", kind: "text", serial: "text", returned_on: "date" },
};
const REQUIRED: Record<Table | "changes", string[]> = {
  employees: ["id", "name"],
  trainings: ["id", "employee_id", "course"],
  devices: ["id", "employee_id"],
  changes: ["date", "table", "id", "field", "value"],
};
const MAX_ROWS = 1000;
const MAX_CHARS = 400_000;
const MAX_COLUMNS = 40;

export const isDate = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && dayToDate(dateToDay(s)) === s;
export const dateToDay = (s: string) => Math.round(Date.parse(s + "T00:00:00Z") / 86_400_000);
export function dayToDate(day: number): string | null {
  // Four-digit years only: dates are compared as text.
  if (!Number.isFinite(day) || day < -700_000 || day > 2_900_000) return null;
  return new Date(Math.round(day) * 86_400_000).toISOString().slice(0, 10);
}
export const addDays = (s: string, n: number) => dayToDate(dateToDay(s) + n) ?? s;

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  const s = text.replace(/^\ufeff/, "");
  const endRow = () => {
    row.push(cell);
    cell = "";
    if (row.length > 1 || row[0].trim() !== "") rows.push(row);
    row = [];
  };
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quoted) {
      if (c === '"' && s[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && cell === "") quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") endRow();
    else if (c !== "\r") cell += c;
  }
  if (quoted) throw new Error("a quoted cell is never closed");
  if (cell !== "" || row.length) endRow();
  return rows.map((r) => r.map((x) => x.trim()));
}

const infer = (cells: string[]): Type => {
  const full = cells.filter((c) => c !== "");
  if (!full.length) return "text";
  if (full.every(isDate)) return "date";
  if (full.every((c) => /^-?\d{1,12}(\.\d{1,6})?$/.test(c))) return "number";
  if (full.every((c) => /^(true|false)$/i.test(c))) return "bool";
  return "text";
};
const convert = (cell: string, type: Type): Value | undefined => {
  if (cell === "") return null;
  if (type === "text") return cell;
  if (type === "date") return isDate(cell) ? cell : undefined;
  if (type === "number") return /^-?\d{1,12}(\.\d{1,6})?$/.test(cell) ? Number(cell) : undefined;
  return /^true$/i.test(cell) ? true : /^false$/i.test(cell) ? false : undefined;
};
const FORMAT: Record<Type, string> = { date: "a date as YYYY-MM-DD", number: "a number", bool: "true or false", text: "text" };

function readTable(name: Table | "changes", csv: string): { head: string[]; body: string[][] } | string {
  if (csv.length > MAX_CHARS) return `${name}: the text is longer than ${MAX_CHARS.toLocaleString("en-US")} characters.`;
  let rows: string[][];
  try {
    rows = parseCsv(csv);
  } catch (e) {
    return `${name}: ${(e as Error).message}.`;
  }
  if (!rows.length) return `${name}: the table is empty. The first row must hold the column names.`;
  const head = rows[0].map((h) => h.toLowerCase().replace(/[\s-]+/g, "_"));
  if (head.length > MAX_COLUMNS) return `${name}: more than ${MAX_COLUMNS} columns.`;
  for (const [i, h] of head.entries()) {
    if (!/^[a-z][a-z0-9_]{0,39}$/.test(h)) return `${name}: column ${i + 1} is called "${h.slice(0, 40)}". Use letters, digits and underscores.`;
    if (KEYWORDS.has(h) && name !== "changes") return `${name}: column "${h}" is a word of the query language. Rename it.`;
    if (name !== "changes" && RELATIONS[name][h]) return `${name}: column "${h}" has the name of a relation. Use ${h}_id for a manager.`;
    if (head.indexOf(h) !== i) return `${name}: column "${h}" appears twice.`;
  }
  const lacking = REQUIRED[name].filter((c) => !head.includes(c));
  if (lacking.length) return `${name}: column ${lacking.map((c) => `"${c}"`).join(", ")} is missing.`;
  const body = rows.slice(1);
  if (body.length > MAX_ROWS) return `${name}: ${body.length.toLocaleString("en-US")} rows. This page takes ${MAX_ROWS.toLocaleString("en-US")} at most.`;
  const short = body.findIndex((r) => r.length !== head.length);
  if (short >= 0) return `${name}: row ${short + 2} has ${body[short].length} cells, the first row has ${head.length}.`;
  return { head, body };
}

export function loadDb(csvs: Csvs): Loaded {
  const errors: string[] = [];
  const notices: string[] = [];
  const schema = {} as Db["schema"];
  const base = {} as Record<Table, Map<string, Row>>;
  for (const t of TABLES) {
    schema[t] = { ...KNOWN[t] };
    base[t] = new Map();
    const read = readTable(t, csvs[t]);
    if (typeof read === "string") { errors.push(read); continue; }
    read.head.forEach((h, c) => (schema[t][h] ??= infer(read.body.map((r) => r[c]))));
    for (const [r, cells] of read.body.entries()) {
      const fields: Record<string, Value> = Object.fromEntries(Object.keys(schema[t]).map((f) => [f, null]));
      for (const [c, h] of read.head.entries()) {
        const v = convert(cells[c], schema[t][h]);
        if (v === undefined) {
          errors.push(`${t}: row ${r + 2}, column ${h}: "${cells[c].slice(0, 40)}" is not ${FORMAT[schema[t][h]]}.`);
        } else fields[h] = v;
      }
      const id = fields.id as string | null;
      if (!id) errors.push(`${t}: row ${r + 2} has no id.`);
      else if (base[t].has(id)) errors.push(`${t}: row ${r + 2} repeats the id ${id}.`);
      else base[t].set(id, { id, table: t, fields });
      if (errors.length > 4) return { db: null, errors, notices };
    }
  }
  if (errors.length) return { db: null, errors, notices };

  for (const t of ["trainings", "devices"] as const) {
    let lost = 0;
    for (const row of [...base[t].values()]) {
      if (!base.employees.has(row.fields.employee_id as string)) { base[t].delete(row.id); lost++; }
    }
    if (lost) notices.push(`${lost} ${t} rows belong to people who are not in the employees table. They are ignored.`);
  }
  let noManager = 0;
  for (const e of base.employees.values()) {
    if (e.fields.manager_id !== null && !base.employees.has(e.fields.manager_id as string)) { e.fields.manager_id = null; noManager++; }
  }
  if (noManager) notices.push(`${noManager} people have a manager_id that is not in the employees table. It counts as blank.`);

  type Change = { date: string; table: Table; id: string; field: string; value: Value };
  const changes: Change[] = [];
  const read = readTable("changes", csvs.changes);
  if (typeof read === "string") errors.push(read);
  else {
    let lost = 0;
    for (const [r, cells] of read.body.entries()) {
      const c = Object.fromEntries(read.head.map((h, i) => [h, cells[i]]));
      const at = `changes: row ${r + 2}`;
      const table = TABLES.find((t) => t === c.table);
      if (!isDate(c.date)) errors.push(`${at}: "${c.date.slice(0, 40)}" is not ${FORMAT.date}.`);
      else if (!table) errors.push(`${at}: the table must be ${TABLES.join(", ")}.`);
      else if (!Object.hasOwn(schema[table], c.field) || c.field === "id" || c.field === "employee_id") errors.push(`${at}: ${table} has no field "${c.field.slice(0, 40)}" that can change.`);
      else if (!base[table].has(c.id)) lost++;
      else {
        const value = convert(c.value, schema[table][c.field]);
        if (value === undefined) errors.push(`${at}: "${c.value.slice(0, 40)}" is not ${FORMAT[schema[table][c.field]]}.`);
        else if (c.field === "manager_id" && value !== null && !base.employees.has(value as string)) errors.push(`${at}: there is no employee ${value}.`);
        else changes.push({ date: c.date, table, id: c.id, field: c.field, value });
      }
      if (errors.length > 4) break;
    }
    if (lost) notices.push(`${lost} dated changes belong to rows that are not in the tables. They are ignored.`);
  }
  if (errors.length) return { db: null, errors, notices };
  changes.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));

  const cache = new Map<string, Snapshot>();
  const asOf = (date: string): Snapshot => {
    const hit = cache.get(date);
    if (hit) return hit;
    const due = changes.filter((c) => c.date <= date);
    const snap = { date, many: { reports: new Map(), trainings: new Map(), devices: new Map() } } as unknown as Snapshot;
    for (const t of TABLES) snap[t] = new Map(base[t]);
    for (const c of due) {
      const row = snap[c.table].get(c.id)!;
      snap[c.table].set(c.id, { ...row, fields: { ...row.fields, [c.field]: c.value } });
    }
    const link = (rel: keyof Snapshot["many"], owner: Value, row: Row) => {
      if (owner === null) return;
      const list = snap.many[rel].get(owner as string);
      if (list) list.push(row);
      else snap.many[rel].set(owner as string, [row]);
    };
    for (const e of snap.employees.values()) link("reports", e.fields.manager_id, e);
    for (const t of snap.trainings.values()) link("trainings", t.fields.employee_id, t);
    for (const d of snap.devices.values()) link("devices", d.fields.employee_id, d);
    if (cache.size > 80) cache.clear();
    cache.set(date, snap);
    return snap;
  };
  const values = (table: Table, field: string) => {
    const out = new Set<Value>();
    for (const r of base[table].values()) out.add(r.fields[field]);
    for (const c of changes) if (c.table === table && c.field === field) out.add(c.value);
    return out;
  };
  return { db: { schema, asOf, values }, errors, notices };
}
