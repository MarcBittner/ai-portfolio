import { isDate, isWorkday, short, weekday, workdays } from "./calendar";
import type { Delivery, Kind, Person, Plan, Rules, Work } from "./types";

export interface Texts { people: string; work: string; rules: string }
export type Read = { plan: Plan } | { errors: string[] };

export const MAX_PEOPLE = 40;
export const MAX_WORK = 80;

export function parseCsv(text: string): { line: number; cells: string[] }[] {
  const first = text.split("\n", 1)[0];
  const sep = first.includes("\t") ? "\t" : first.includes(",") || !first.includes(";") ? "," : ";";
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const end = () => {
    cells.push(cell.trim());
    if (cells.some(Boolean)) rows.push({ line: start, cells });
    cells = []; cell = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"' && cell.trim() === "") { quoted = true; cell = ""; }
    else if (c === sep) { cells.push(cell.trim()); cell = ""; }
    else if (c === "\n") { end(); start = line; }
    else if (c !== "\r" && c !== "\uFEFF") cell += c;
  }
  end();
  return rows;
}

type Row = { line: number; get: (column: string) => string };

const COLUMNS = {
  People: ["person", "team", "writes", "approves", "on call weeks", "away"],
  Work: ["id", "title", "team", "area", "kind", "owner", "days left", "approval days", "service", "after", "customer", "delivery",
    "import days", "promised for", "date can move"],
  Rules: ["rule", "value", "date", "minutes"],
};

function table(box: keyof typeof COLUMNS, text: string, errors: string[]): Row[] {
  const [head, ...rows] = parseCsv(text);
  if (!head) { errors.push(`${box}: the box is empty.`); return []; }
  const names = head.cells.map((c) => c.toLowerCase());
  const missing = COLUMNS[box].filter((c) => !names.includes(c));
  if (missing.length) {
    errors.push(...missing.map((c) => `${box}: the column "${c}" is missing.`));
    return [];
  }
  if (!rows.length) errors.push(`${box}: there are no rows under the column names.`);
  return rows.map((r) => ({ line: r.line, get: (c) => r.cells[names.indexOf(c)] ?? "" }));
}

const list = (text: string) => text.split(";").map((x) => x.trim()).filter(Boolean);
const lower = (text: string) => list(text).map((x) => x.toLowerCase());

export function readPlan(texts: Texts): Read {
  const errors: string[] = [];
  const rules = readRules(table("Rules", texts.rules, errors), errors);
  const lastDay = rules ? workdays(rules).at(-1)! : "";

  const people: Person[] = [];
  for (const row of table("People", texts.people, errors)) {
    const at = (m: string) => errors.push(`People, line ${row.line}: ${m}`);
    const id = row.get("person");
    if (!id) at('"person" is empty.');
    else if (people.some((p) => p.id === id)) at(`"${id}" is there twice.`);
    if (!row.get("team")) at('"team" is empty.');
    const onCall = [...new Set(list(row.get("on call weeks")))];
    for (const w of onCall) {
      if (!isDate(w)) at(`"${w}" is not a date like 2027-01-11.`);
      else if (weekday(w) !== 1) at(`on call week ${w} is not a Monday.`);
    }
    const away = list(row.get("away")).map((x) => {
      const [from, to = from] = x.split("..").map((d) => d.trim());
      if (!isDate(from) || !isDate(to)) at(`"${x}" is not a date or a range like 2027-02-01..2027-02-05.`);
      else if (from > to) at(`"${x}" ends before it starts.`);
      return { from, to };
    });
    people.push({ id, team: row.get("team"), writes: lower(row.get("writes")), approves: lower(row.get("approves")), onCall, away });
  }

  const work: Work[] = [];
  for (const row of table("Work", texts.work, errors)) {
    const at = (m: string) => errors.push(`Work, line ${row.line}: ${m}`);
    const id = row.get("id");
    if (!id) at('"id" is empty.');
    else if (work.some((w) => w.id === id)) at(`"${id}" is there twice.`);
    if (!row.get("title")) at('"title" is empty.');
    const whole = (column: string, max: number) => {
      const text = row.get(column);
      if (!/^\d+$/.test(text) || Number(text) > max) at(`"${column}" must be a whole number from 0 to ${max}, not "${text}".`);
      return Number(text);
    };
    const oneOf = <T extends string>(column: string, options: T[]): T => {
      const text = row.get(column).toLowerCase() as T;
      if (!options.includes(text)) at(`"${column}" must be ${options.slice(0, -1).join(", ")} or ${options.at(-1)}, not "${row.get(column)}".`);
      return text;
    };
    const kind = oneOf<Kind>("kind", ["feature", "security", "reliability", "velocity"]);
    const delivery = oneOf<Delivery>("delivery", ["cloud", "self-hosted", "air-gapped"]);
    const days = whole("days left", 60);
    const review = whole("approval days", 20);
    const importDays = delivery === "air-gapped" ? whole("import days", 40) : 0;
    const area = row.get("area").toLowerCase();
    if (!area) at('"area" is empty.');
    const owner = row.get("owner");
    const who = people.find((p) => p.id === owner);
    if (!who) at(`the owner "${owner}" is not in the People box.`);
    else if (area && days > 0 && !who.writes.includes(area)) at(`${owner} does not write ${area}.`);
    const service = row.get("service").toLowerCase();
    if (service && rules && !rules.services.some((s) => s.name === service)) at(`the service "${service}" has no line in the Rules box.`);
    const due = row.get("promised for");
    if (due && !isDate(due)) at(`"${due}" is not a date like 2027-01-11.`);
    else if (due && rules && due > lastDay) at(`${due} is later than this tool looks (${lastDay}).`);
    const fixed = due ? oneOf("date can move", ["yes", "no"]) === "no" : false;
    if (due && !row.get("customer")) at("a promise needs a customer.");
    work.push({ id, title: row.get("title"), team: row.get("team"), area, kind, owner, days, review, service, after: row.get("after"),
      customer: row.get("customer"), delivery, importDays, due, fixed });
  }
  for (const w of work) if (w.after && !work.some((x) => x.id === w.after)) errors.push(`Work: ${w.id} waits for "${w.after}", which is not in the list.`);
  const circle = findCircle(work);
  if (circle) errors.push(`Work: ${circle.join(" and ")} wait for each other, so none can start.`);
  if (people.length > MAX_PEOPLE) errors.push(`People: ${people.length} rows, the most is ${MAX_PEOPLE}.`);
  if (work.length > MAX_WORK) errors.push(`Work: ${work.length} rows, the most is ${MAX_WORK}.`);

  return errors.length || !rules ? { errors } : { plan: { people, work, rules, coaching: [], stopped: [] } };
}

function findCircle(work: Work[]): string[] | null {
  const after = new Map(work.map((w) => [w.id, w.after]));
  for (const w of work) {
    const path = [w.id];
    for (let next = w.after; next; next = after.get(next) ?? "") {
      if (next === w.id) return path;
      if (path.includes(next)) break;
      path.push(next);
    }
  }
  return null;
}

const NUMBERS = {
  "soak days before a release": "soakDays",
  "coaching days": "coachingDays",
  "handover days": "handoverDays",
  "least % for security and reliability": "floor",
} as const;

function readRules(rows: Row[], errors: string[]): Rules | null {
  if (!rows.length) return null;
  const before = errors.length;
  const rules: Rules = { today: "", cuts: [], holidays: [], soakDays: 0, coachingDays: 0, handoverDays: 0, floor: 0, services: [], outages: [] };
  const seen = new Set<string>();
  const outageLines: { service: string; line: number }[] = [];
  for (const row of rows) {
    const at = (m: string) => errors.push(`Rules, line ${row.line}: ${m}`);
    const rule = row.get("rule").toLowerCase();
    const value = row.get("value");
    const date = () => {
      const d = row.get("date") || value;
      if (!isDate(d)) at(`"${d}" is not a date like 2027-01-11.`);
      return d;
    };
    if (rule === "today") { rules.today = date(); seen.add(rule); }
    else if (rule === "self-hosted release") rules.cuts.push(date());
    else if (rule === "holiday") rules.holidays.push(date());
    else if (rule in NUMBERS) {
      const max = rule.startsWith("least") ? 100 : 30;
      if (!/^\d+$/.test(value) || Number(value) > max) at(`"${rule}" must be a whole number from 0 to ${max}, not "${value}".`);
      rules[NUMBERS[rule as keyof typeof NUMBERS]] = Number(value);
      seen.add(rule);
    } else if (rule.startsWith("service:")) {
      const target = Number(value);
      if (!(target >= 90 && target <= 99.999)) at(`the target must be between 90 and 99.999 percent, not "${value}".`);
      rules.services.push({ name: rule.slice(8).trim(), target });
    } else if (rule.startsWith("outage:")) {
      const minutes = Number(row.get("minutes"));
      if (!(minutes > 0 && minutes <= 40320)) at(`"minutes" must be above 0 and at most 40320, not "${row.get("minutes")}".`);
      const service = rule.slice(7).trim();
      rules.outages.push({ service, date: date(), minutes });
      outageLines.push({ service, line: row.line });
    } else at(`"${row.get("rule")}" is not a rule this tool knows.`);
  }
  for (const need of ["today", ...Object.keys(NUMBERS)]) if (!seen.has(need)) errors.push(`Rules: the line "${need}" is missing.`);
  for (const o of outageLines) {
    if (!rules.services.some((s) => s.name === o.service)) errors.push(`Rules, line ${o.line}: there is no "service: ${o.service}" line for this outage.`);
  }
  if (errors.length > before) return null;
  if (!isWorkday(rules.today, rules.holidays)) {
    errors.push(`Rules: today (${rules.today}) is not a working day.`);
    return null;
  }
  rules.cuts.sort();
  const last = workdays(rules).at(-1)!;
  const far = rules.cuts.find((c) => c > last);
  if (far) { errors.push(`Rules: the release on ${short(far)} is later than this tool looks (${last}).`); return null; }
  return rules;
}

const quote = (cell: string | number) => (/[",\n\t]/.test(String(cell)) ? `"${String(cell).replaceAll('"', '""')}"` : String(cell));
const lines = (head: string[], rows: (string | number)[][]) => [head, ...rows].map((r) => r.map(quote).join(",")).join("\n") + "\n";

export function toText(plan: Plan): Texts {
  const r = plan.rules;
  return {
    people: lines(COLUMNS.People, plan.people.map((p) => [p.id, p.team, p.writes.join(";"), p.approves.join(";"), p.onCall.join(";"),
      p.away.map((a) => (a.from === a.to ? a.from : `${a.from}..${a.to}`)).join(";")])),
    work: lines(COLUMNS.Work, plan.work.map((w) => [w.id, w.title, w.team, w.area, w.kind, w.owner, w.days, w.review, w.service, w.after,
      w.customer, w.delivery, w.delivery === "air-gapped" ? w.importDays : "", w.due, w.due ? (w.fixed ? "no" : "yes") : ""])),
    rules: lines(COLUMNS.Rules, [
      ["today", r.today, "", ""],
      ...r.cuts.map((c) => ["self-hosted release", "", c, ""]),
      ...r.holidays.map((c) => ["holiday", "", c, ""]),
      ...Object.entries(NUMBERS).map(([name, key]) => [name, r[key], "", ""]),
      ...r.services.map((s) => [`service: ${s.name}`, s.target, "", ""]),
      ...r.outages.map((o) => [`outage: ${o.service}`, "", o.date, o.minutes]),
    ]),
  };
}
