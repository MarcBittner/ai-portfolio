import { WEEKS, type Data, type Item, type LogLine, type Person } from "./engine";

export interface Texts { people: string; work: string; log: string }
const LIMITS = { People: 40, Work: 40, "Time log": 5000 };
const SHOWN = 8;
type Name = keyof typeof LIMITS;

const dict = <T,>(): Record<string, T> => Object.create(null) as Record<string, T>;

/** Lines with their number, split by the separator the first line uses. */
export function cells(text: string): [number, string[]][] {
  const src = text.replace(/^\ufeff/, "");
  const head = src.slice(0, src.search(/\r?\n|$/));
  const sep = ["\t", ";", ","].find((s) => head.includes(s)) ?? ",";
  const out: [number, string[]][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  let line = 1;
  let started = 1;
  const endRow = () => {
    row.push(cell.trim());
    if (row.some(Boolean)) out.push([started, row]);
    row = [];
    cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') cell += c;
      else if (src[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === sep) { row.push(cell.trim()); cell = ""; }
    else if (c === "\n") { endRow(); started = line; }
    else if (c !== "\r") cell += c;
  }
  endRow();
  return out;
}

const key = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

class Row {
  constructor(private table: Table, readonly line: number, private cell: string[]) {}
  text(col: string): string { return (this.cell[this.table.at[key(col)] ?? -1] ?? "").slice(0, 120); }
  fail(why: string): void { this.table.errors.push(`${this.table.name}, line ${this.line}: ${why}`); }
  must(col: string): string {
    const t = this.text(col);
    if (!t) this.fail(`"${col}" is empty.`);
    return t;
  }
  num(col: string, from: number, to: number, whole: boolean, empty?: number): number {
    const t = this.text(col).replace(/^\$/, "").replace(/(\d),(?=\d{3}\b)/g, "$1");
    if (!t && empty !== undefined) return empty;
    const n = /^-?\d+(\.\d+)?$/.test(t) ? Number(t) : NaN;
    if (Number.isNaN(n)) this.fail(t ? `"${t}" in "${col}" is not a number.` : `"${col}" is empty.`);
    else if (n < from || n > to) this.fail(`"${col}" must be from ${from} to ${to}.`);
    else if (whole && !Number.isInteger(n)) this.fail(`"${col}" must be a whole number.`);
    return n;
  }
}

class Table {
  at = dict<number>();
  rows: Row[] = [];
  constructor(readonly name: Name, text: string, needed: string[], readonly errors: string[]) {
    const all = cells(text);
    if (!all.length) { errors.push(`${name}: the table is empty.`); return; }
    all[0][1].forEach((h, i) => { this.at[key(h)] ??= i; });
    const missing = needed.filter((n) => this.at[key(n)] === undefined);
    missing.forEach((m) => errors.push(`${name}: the column "${m}" is missing.`));
    if (missing.length) return;
    if (all.length === 1) errors.push(`${name}: there is no line under the heading.`);
    else if (all.length - 1 > LIMITS[name]) errors.push(`${name}: at most ${LIMITS[name]} lines, this has ${all.length - 1}.`);
    else this.rows = all.slice(1).map(([line, cell]) => new Row(this, line, cell));
  }
}

function readNeeds(row: Row, skills: Set<string>): Record<string, number> {
  const out = dict<number>();
  for (const part of row.text("Needs").split(";").map((p) => p.trim()).filter(Boolean)) {
    const m = /^(.+?)[\s:]+(\d+(?:\.\d+)?)$/.exec(part);
    if (!m) { row.fail(`"${part}" in "Needs" should be a skill and its hours, such as "Integration 40".`); continue; }
    if (!skills.has(m[1])) row.fail(`nobody in the People table has the skill "${m[1]}".`);
    if (Number(m[2]) > 10000) row.fail(`"${part}" is more than 10000 hours.`);
    out[m[1]] = (out[m[1]] ?? 0) + Number(m[2]);
  }
  return { ...out };
}

export function readAll(texts: Texts): { data: Data | null; errors: string[] } {
  const errors: string[] = [];
  const p = new Table("People", texts.people, ["Person", "Skill", "Hours a week", "Kind", "Rate"], errors);
  const w = new Table("Work", texts.work, ["Code", "Name", "State", "Due week", "Value a week", "Needs"], errors);
  const l = new Table("Time log", texts.log, ["Week", "Person", "Charged to", "Type", "Hours"], errors);

  const names = new Set<string>();
  const people = p.rows.map((r): Person => {
    const name = r.must("Person");
    if (names.has(name)) r.fail(`"${name}" is there twice.`);
    names.add(name);
    const kind = r.text("Kind").toLowerCase();
    if (kind !== "employee" && kind !== "contractor") r.fail(`"Kind" must be employee or contractor.`);
    return {
      name, skill: r.must("Skill"), hours: r.num("Hours a week", 1, 80, false), kind: kind as Person["kind"],
      rate: r.num("Rate", 0, 1000, false), until: r.num("Last week", 0, WEEKS, true, WEEKS),
    };
  });
  const skills = new Set(people.map((x) => x.skill));

  const codes = new Set<string>();
  const items = w.rows.map((r): Item => {
    const code = r.must("Code").toUpperCase();
    if (code === "RUN" || code === "NONE") r.fail(`"${code}" is kept for ${code === "RUN" ? "run work" : "hours without an item"}. Use another code.`);
    if (codes.has(code)) r.fail(`"${code}" is there twice.`);
    codes.add(code);
    const state = r.text("State").toLowerCase();
    if (state !== "open" && state !== "shipped") r.fail(`"State" must be open or shipped.`);
    const open = state !== "shipped";
    const must = r.text("Must land").toLowerCase();
    if (!["", "yes", "no"].includes(must)) r.fail(`"Must land" must be yes or no.`);
    return {
      code, name: r.must("Name"), state: open ? "open" : "shipped",
      live: open ? null : r.num("Live week", -100, 26, true),
      must: open && must === "yes",
      due: open ? r.num("Due week", 1, WEEKS, true) : WEEKS,
      value: open ? r.num("Value a week", 0, 1e7, false, 0) : 0,
      minWeeks: open ? r.num("Shortest weeks", 1, WEEKS, true, 1) : 1,
      after: r.text("After").toUpperCase() || null,
      needs: open ? readNeeds(r, skills) : {},
    };
  });
  const byCode = new Map(items.map((i) => [i.code, i]));
  items.forEach((i, n) => {
    if (!i.after) return;
    if (!codes.has(i.after)) { w.rows[n].fail(`"${i.after}" in "After" is no code in this table.`); i.after = null; }
  });
  for (const i of items) {
    const seen = [i.code];
    for (let at = i.after; at; at = byCode.get(at)!.after) {
      if (at === i.code) {
        errors.push(seen.length === 1 ? `Work: ${i.code} waits for itself.` : `Work: ${seen.join(" and ")} wait for each other.`);
        break;
      }
      if (seen.includes(at)) break;
      seen.push(at);
    }
  }
  if (w.rows.length && !items.some((i) => i.state === "open")) errors.push("Work: there is no open item, so there is nothing to plan.");

  const log = l.rows.map((r): LogLine => {
    const person = r.must("Person");
    if (person && !names.has(person)) r.fail(`"${person}" is not in the People table.`);
    const charged = r.must("Charged to").toUpperCase();
    if (charged && charged !== "RUN" && !codes.has(charged)) r.fail(`"${charged}" is no code in the Work table. Use RUN for run work.`);
    const about = r.text("About").toUpperCase();
    if (about && !codes.has(about)) r.fail(`"${about}" in "About" is no code in the Work table.`);
    return { week: r.num("Week", 1, 26, true), person, charged, ticket: r.text("Ticket"), type: r.text("Type").toLowerCase(), about, hours: r.num("Hours", 0, 80, false) };
  });

  const first = Math.min(...log.map((x) => x.week));
  if (log.length && first > 1) errors.push(`Time log: the first week is ${first}. Number the weeks of the log from 1.`);

  if (errors.length > SHOWN) return { data: null, errors: [...errors.slice(0, SHOWN), `And ${errors.length - SHOWN} more.`] };
  return { data: errors.length ? null : { people, items, log }, errors };
}

/** Rewrites one value in the pasted table, so that the text and the plan stay the same thing. */
export function withValue(work: string, code: string, value: number): string {
  const rows = cells(work).map(([, c]) => [...c]);
  const at = rows[0].findIndex((h) => key(h) === "valueaweek");
  const codeAt = rows[0].findIndex((h) => key(h) === "code");
  for (const r of rows.slice(1)) if (r[codeAt]?.toUpperCase() === code) { while (r.length <= at) r.push(""); r[at] = String(value); }
  return toCsv(rows, false).replace(/\r\n/g, "\n");
}

/** `guard` puts a quote mark before text that a spreadsheet would run as a formula. */
export function toCsv(rows: (string | number)[][], guard = true): string {
  const cell = (c: string | number) => {
    const s = guard && typeof c === "string" && /^[=+\-@\t]/.test(c) ? `'${c}` : String(c);
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return rows.map((r) => r.map(cell).join(",") + "\r\n").join("");
}
