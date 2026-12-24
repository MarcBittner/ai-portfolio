import { iso, parseDay } from "./calendar";
import { inOrder } from "./engine";
import type { Part, Person, Route } from "./types";

export const MAX_OPEN = 8;
const MAX_PARTS = 40;
const MAX_PEOPLE = 8;

const PART_COLUMNS = [
  "Exhibit", "Part", "Needs", "As drawn", "Lead days", "Work days", "Cost",
  "Open question", "Chance %", "Fallback", "Fallback lead days", "Fallback work days", "Fallback cost", "Idea worth",
  "Test skill", "Test days", "Test lead days", "Test cost", "Must be", "Limit", "Unit", "Share %", "Runs a day",
];
const PEOPLE_COLUMNS = ["Person", "Skills", "Day rate", "Free from", "Free until", "On the project"];

const clean = (v: string | number) => String(v).replace(/[\t\r\n]+/g, " ");
const toSheet = (columns: string[], rows: (string | number)[][]) =>
  [columns, ...rows].map((r) => r.map(clean).join("\t")).join("\n");

export function partsToSheet(parts: Part[]): string {
  return toSheet(
    PART_COLUMNS,
    parts.map((x) => {
      const u = x.unknown;
      const known = [x.exhibit, x.name, x.needs.join("; "), x.drawn.label, x.drawn.lead, x.drawn.work, x.drawn.cost];
      if (!u) return [...known, ...Array(PART_COLUMNS.length - known.length).fill("")];
      const f = u.fallback;
      return [
        ...known, u.question, u.odds, f.label, f.lead, f.work, f.cost, u.ideaValue, u.skill, u.testDays, u.testLead, u.testCost,
        u.pass.atMost ? "at most" : "at least", u.pass.limit, u.pass.unit, u.pass.share, u.pass.runsPerDay,
      ];
    }),
  );
}

export function peopleToSheet(people: Person[]): string {
  return toSheet(
    PEOPLE_COLUMNS,
    people.map((x) => [x.name, x.skills.join("; "), x.rate, iso(x.from), iso(x.until), x.onProject ? "yes" : "no"]),
  );
}

function split(text: string): string[][] {
  const tab = text.split("\n")[0].includes("\t") ? "\t" : ",";
  const rows: string[][] = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const row = rows[rows.length - 1];
    if (quoted) {
      if (c !== '"') row[row.length - 1] += c;
      else if (text[i + 1] === '"') row[row.length - 1] += text[++i];
      else quoted = false;
    } else if (c === '"' && !row[row.length - 1]) quoted = true;
    else if (c === tab) row.push("");
    else if (c === "\n") rows.push([""]);
    else if (c !== "\r") row[row.length - 1] += c;
  }
  return rows.map((r) => r.map((c) => c.trim()));
}

type Row = { at: string; get: (column: string) => string };

function table(title: string, text: string, required: string[], errors: string[]): Row[] {
  const [head, ...body] = split(text.trim());
  const names = head.map((h) => h.toLowerCase());
  const missing = required.filter((c) => !names.includes(c.toLowerCase()));
  if (missing.length) {
    errors.push(`${title}: the first row must name the columns. Missing: ${missing.join(", ")}.`);
    return [];
  }
  return body
    .map((cells, i) => ({
      cells,
      at: `${title}, row ${i + 2}`,
      get: (column: string) => cells[names.indexOf(column.toLowerCase())] ?? "",
    }))
    .filter((r) => r.cells.some(Boolean));
}

/** A number inside its limits, or an error that names the row and the column. */
function numberIn(row: Row, column: string, lo: number, hi: number, errors: string[], blank?: number): number {
  const raw = row.get(column);
  if (!raw && blank !== undefined) return blank;
  const value = raw ? Number(raw.replace(/^[$€£]\s*/, "").replace(/%$/, "").replace(/,(?=\d{3}(\D|$))/g, "")) : NaN;
  if (value >= lo && value <= hi) return value;
  errors.push(`${row.at}: ${column} must be a number from ${lo} to ${hi.toLocaleString("en-US")}, not “${raw}”.`);
  return lo;
}

const whole = (row: Row, column: string, lo: number, hi: number, errors: string[], blank?: number) =>
  Math.ceil(numberIn(row, column, lo, hi, errors, blank));

const MONEY = 100_000_000;

function readPart(row: Row, errors: string[]): Part {
  const route = (prefix: string, label: string): Route => {
    const col = (c: string) => (prefix ? `${prefix} ${c.toLowerCase()}` : c);
    return {
      label,
      lead: whole(row, col("Lead days"), 0, 365, errors, 0),
      work: whole(row, col("Work days"), 0, 200, errors, 0),
      cost: numberIn(row, col("Cost"), 0, MONEY, errors, 0),
    };
  };
  const list = (v: string) => v.split(";").map((x) => x.trim()).filter(Boolean);
  const part: Part = {
    name: row.get("Part"),
    exhibit: row.get("Exhibit"),
    needs: list(row.get("Needs")),
    drawn: route("", row.get("As drawn") || row.get("Part")),
  };
  if (!part.name) errors.push(`${row.at}: Part has no name.`);
  const question = row.get("Open question");
  if (!question) return part;
  const side = row.get("Must be").toLowerCase();
  if (side !== "at most" && side !== "at least") errors.push(`${row.at}: Must be has to say “at most” or “at least”.`);
  for (const column of ["Fallback", "Test skill"]) {
    if (!row.get(column)) errors.push(`${row.at}: an open question needs ${column}.`);
  }
  part.unknown = {
    question,
    odds: numberIn(row, "Chance %", 0, 100, errors),
    fallback: route("Fallback", row.get("Fallback")),
    ideaValue: numberIn(row, "Idea worth", 0, MONEY, errors),
    skill: row.get("Test skill").toLowerCase(),
    testDays: whole(row, "Test days", 1, 90, errors),
    testLead: whole(row, "Test lead days", 0, 180, errors, 0),
    testCost: numberIn(row, "Test cost", 0, MONEY, errors, 0),
    pass: {
      atMost: side === "at most",
      limit: numberIn(row, "Limit", -1e9, 1e9, errors),
      unit: row.get("Unit"),
      share: numberIn(row, "Share %", 50, 99.9, errors, 95),
      runsPerDay: whole(row, "Runs a day", 1, 100_000, errors, 20),
    },
  };
  return part;
}

function readPerson(row: Row, errors: string[]): Person {
  const date = (column: string) => {
    const day = parseDay(row.get(column));
    if (day === null) errors.push(`${row.at}: ${column} must be a real date like 2027-02-15, not “${row.get(column)}”.`);
    return day ?? 0;
  };
  const person: Person = {
    name: row.get("Person"),
    skills: row.get("Skills").toLowerCase().split(";").map((x) => x.trim()).filter(Boolean),
    rate: numberIn(row, "Day rate", 0, 100_000, errors),
    from: date("Free from"),
    until: date("Free until"),
    onProject: !/^(no|n|false|0)$/i.test(row.get("On the project")),
  };
  if (!person.name) errors.push(`${row.at}: Person has no name.`);
  if (person.until < person.from) errors.push(`${row.at}: Free until is before Free from.`);
  return person;
}

export function readSheets(partText: string, peopleText: string): { parts: Part[]; people: Person[]; errors: string[] } {
  const errors: string[] = [];
  const parts = table("Parts", partText, ["Part", "Work days"], errors).map((r) => ({ at: r.at, part: readPart(r, errors) }));
  const people = table("People", peopleText, ["Person", "Skills", "Day rate", "Free from", "Free until"], errors).map((r) => ({
    at: r.at,
    person: readPerson(r, errors),
  }));
  const seen = new Set<string>();
  for (const { at, part } of parts) {
    if (seen.has(part.name)) errors.push(`${at}: “${part.name}” is listed twice.`);
    seen.add(part.name);
  }
  for (const { at, part } of parts) {
    for (const n of part.needs) if (!seen.has(n)) errors.push(`${at}: needs “${n}”, which is not in the sheet.`);
  }
  const names = new Set<string>();
  for (const { at, person } of people) {
    if (names.has(person.name)) errors.push(`${at}: “${person.name}” is listed twice.`);
    names.add(person.name);
  }
  const all = parts.map((x) => x.part);
  if (!errors.length && !all.length) errors.push("Parts: the sheet has no rows under its header.");
  if (all.length > MAX_PARTS) errors.push(`Parts: at most ${MAX_PARTS} parts.`);
  if (people.length > MAX_PEOPLE) errors.push(`People: at most ${MAX_PEOPLE} people.`);
  if (all.filter((x) => x.unknown).length > MAX_OPEN) errors.push(`Parts: at most ${MAX_OPEN} open questions, so that every combination can be compared.`);
  if (!errors.length && !inOrder(all)) {
    const stuck = new Set(all.map((x) => x.name));
    // Peel off what can be placed from either side; what stays is the circle.
    for (let before = -1; before !== stuck.size; ) {
      before = stuck.size;
      for (const x of all) {
        const waits = x.needs.some((n) => stuck.has(n));
        const wanted = all.some((y) => stuck.has(y.name) && y.needs.includes(x.name));
        if (!waits || !wanted) stuck.delete(x.name);
      }
    }
    errors.push(`Parts: ${[...stuck].join(", ")} wait for each other in a circle.`);
  }
  return { parts: all, people: people.map((x) => x.person), errors };
}
