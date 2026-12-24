import { YEARS } from "./rulebook";
import type { Book, Person, Plan } from "./types";

export const COLUMNS = [
  "id", "employer", "class", "plan_start", "self_allowance", "per_dependent", "age_pricing", "pretax_payroll",
  "pay_type", "pay", "age", "dependents", "silver_premium", "market", "premium", "notice",
] as const;
type Column = (typeof COLUMNS)[number];
const PLAN_COLUMNS: Column[] = ["plan_start", "self_allowance", "per_dependent", "age_pricing", "pretax_payroll"];
export const MAX_PEOPLE = 5000;
const MAX_ERRORS = 8;

function splitCsv(text: string): { line: number; cells: string[] }[] {
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let cell = "";
  let quoted = false;
  let line = 1;
  let start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ line: start, cells: cells.map((c) => c.trim()) });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { cells.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); start = line; }
    else if (c !== "\r") cell += c;
  }
  endRow();
  return rows;
}

const quoteCell = (s: string) => (/[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);

export function writeCensus(book: Book): string {
  const plans = new Map(book.plans.map((p) => [p.id, p]));
  const money = (c: number) => (c / 100).toFixed(2);
  const lines = book.people.map((p) => {
    const t = plans.get(p.planId)!;
    return [
      p.id, t.employer, t.className, t.start, money(t.selfAllowance), money(t.perDependent), t.agePricing, t.pretaxPayroll ? "yes" : "no",
      p.payType, money(p.pay), String(p.age), String(p.dependents), money(p.silverPremium), p.market, money(p.premium), p.notice === null ? "" : money(p.notice),
    ].map(quoteCell).join(",");
  });
  return [COLUMNS.join(","), ...lines].join("\n");
}

export function parseCensus(text: string): { book: Book } | { errors: string[] } {
  const [head, ...rows] = splitCsv(text.replace(/^\uFEFF/, ""));
  if (!head || !rows.length) return { errors: ["There are no people here. Paste a header line and at least one row."] };
  const names = head.cells.map((c) => c.toLowerCase());
  const missing = COLUMNS.filter((c) => !names.includes(c));
  if (missing.length) return { errors: [`Missing column: ${missing.join(", ")}`] };
  if (rows.length > MAX_PEOPLE) return { errors: [`${rows.length} people is more than the limit of ${MAX_PEOPLE}.`] };

  const errors: string[] = [];
  const plans = new Map<string, { plan: Plan; raw: Record<Column, string> }>();
  const people: Person[] = [];
  const ids = new Set<string>();
  // Plan ids stay the short prefix of the sample ids where there is one, so a round trip changes nothing.
  const usedPlanIds = new Set<string>();
  for (const { line, cells } of rows) {
    if (errors.length >= MAX_ERRORS) break;
    const before = errors.length;
    const raw = Object.fromEntries(COLUMNS.map((c) => [c, cells[names.indexOf(c)] ?? ""])) as Record<Column, string>;
    // A pasted value can run to thousands of characters; the message only has to show which one it is.
    const fail = (c: Column, what: string) => errors.push(`Line ${line}, ${c}: ${what.replace(/"([^"]{40})[^"]{4,}"/g, '"$1..."')}`);
    const money = (c: Column) => {
      const m = /^\$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$/.exec(raw[c]);
      if (!m || Number(m[1].replaceAll(",", "")) > 1_000_000) { fail(c, `"${raw[c]}" is not an amount`); return 0; }
      return Number(m[1].replaceAll(",", "")) * 100 + Number((m[2] ?? "").padEnd(2, "0"));
    };
    const whole = (c: Column, low: number, high: number) => {
      const n = /^\d+$/.test(raw[c]) ? Number(raw[c]) : NaN;
      if (!(n >= low && n <= high)) fail(c, `"${raw[c]}" is not a whole number from ${low} to ${high}`);
      return n;
    };
    const one = <T extends string>(c: Column, ...allowed: T[]): T => {
      const v = raw[c].toLowerCase() as T;
      if (!allowed.includes(v)) fail(c, `"${raw[c]}" must be ${allowed.join(" or ")}`);
      return v;
    };

    if (!raw.id) fail("id", "is empty");
    else if (ids.has(raw.id)) fail("id", `"${raw.id}" is used twice`);
    ids.add(raw.id);
    if (!raw.employer) fail("employer", "is empty");
    if (!raw.class) fail("class", "is empty");

    const key = `${raw.employer}\n${raw.class}`;
    let known = plans.get(key);
    if (known) {
      const terms = known.raw;
      for (const c of PLAN_COLUMNS)
        if (terms[c].toLowerCase() !== raw[c].toLowerCase()) fail(c, `"${raw[c]}" differs from "${terms[c]}" given earlier for ${raw.employer} ${raw.class}`);
    } else {
      if (!/^\d{4}-(0[1-9]|1[0-2])-01$/.test(raw.plan_start) || !YEARS[Number(raw.plan_start.slice(0, 4))])
        fail("plan_start", `"${raw.plan_start}" must be the first of a month in ${Object.keys(YEARS).join(", ")}, such as 2026-07-01`);
      const prefix = raw.id.replace(/-?\d+$/, "") || "class";
      let id = prefix;
      for (let n = 2; usedPlanIds.has(id); n++) id = `${prefix}-${n}`;
      usedPlanIds.add(id);
      known = {
        raw,
        plan: {
          id, employer: raw.employer, className: raw.class, start: raw.plan_start, selfAllowance: money("self_allowance"), perDependent: money("per_dependent"),
          agePricing: one("age_pricing", "flat", "by age"), pretaxPayroll: one("pretax_payroll", "yes", "no") === "yes",
        },
      };
      plans.set(key, known);
    }
    const person: Person = {
      id: raw.id, planId: known.plan.id, payType: one("pay_type", "hourly", "salary"), pay: money("pay"), age: whole("age", 15, 99),
      dependents: whole("dependents", 0, 20), silverPremium: money("silver_premium"), market: one("market", "on", "off"),
      premium: money("premium"), notice: raw.notice ? money("notice") : null,
    };
    if (errors.length === before) people.push(person);
  }
  return errors.length ? { errors } : { book: { plans: [...plans.values()].map((p) => p.plan), people } };
}
