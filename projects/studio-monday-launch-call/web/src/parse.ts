import { isDate } from "./dates.ts";
import { forecast } from "./forecast.ts";
import { CRAFTS } from "./types.ts";
import type { Job, Says, Studio, Way } from "./types.ts";

export const FILES = ["launches", "parts", "tests", "crew"] as const;
export type File = (typeof FILES)[number];
export type Texts = Record<File, string>;
export interface Fault { file: File; line: number; text: string }

export const COLUMNS: Record<File, string[]> = {
  launches: ["launch", "work", "stage", "producer_says", "promised", "date_type", "fee", "late_cost_per_week", "round_days",
    "prep_days", "approval_days", "planned_rounds", "producer", "technologist", "engineer", "designer", "reviewer"],
  parts: ["launch", "part", "bar", "outputs_per_week", "check_minutes", "fee_share", "fallback"],
  tests: ["launch", "part", "round", "passed", "cases"],
  crew: ["craft", "days_per_week", "freelance_day_rate", "starts_in_weeks"],
};
const NEEDS = ["producer", "technologist", "engineer", "designer", "reviewer"];
const MOST = { launches: 12, parts: 80, tests: 1_000, crew: 5 };
const LONGEST = 200_000;
const MOST_FAULTS = 8;

/** Comma or tab separated, with quoted cells. */
export function rows(text: string): { line: number; cells: string[] }[] {
  const clean = text.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  const by = clean.split("\n", 1)[0].includes("\t") ? "\t" : ",";
  const out: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let cell = "";
  let quoted = false;
  let line = 1;
  let start = 1;
  const endRow = () => {
    cells.push(cell.trim());
    if (cells.some(Boolean)) out.push({ line: start, cells });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    if (ch === "\n") line += 1;
    if (quoted) {
      if (ch !== '"') cell += ch;
      else if (clean[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else quoted = false;
    } else if (ch === '"' && !cell.trim()) {
      cell = "";
      quoted = true;
    } else if (ch === by) {
      cells.push(cell.trim());
      cell = "";
    } else if (ch === "\n") {
      endRow();
      start = line;
    } else cell += ch;
  }
  endRow();
  return out;
}

export function read(texts: Texts, monday = "2027-01-11"): { studio: Studio | null; faults: Fault[] } {
  const faults: Fault[] = [];
  type Row = { line: number; at: Record<string, string> };

  const table = (file: File): Row[] => {
    const say = (line: number, text: string) => void faults.push({ file, line, text });
    if (texts[file].length > LONGEST) return say(1, `This table is too long: at most ${LONGEST.toLocaleString("en-US")} characters.`), [];
    const [head, ...body] = rows(texts[file]);
    if (!head) return say(1, "This table is empty."), [];
    const names = head.cells.map((c) => c.toLowerCase());
    const missing = COLUMNS[file].filter((c) => !names.includes(c));
    if (missing.length) return say(head.line, `The first line lacks the column ${missing.join(", ")}.`), [];
    if (body.length > MOST[file]) return say(body[MOST[file]].line, `At most ${MOST[file].toLocaleString("en-US")} rows here.`), [];
    return body.map(({ line, cells }) => ({ line, at: Object.fromEntries(COLUMNS[file].map((c) => [c, cells[names.indexOf(c)] ?? ""])) }));
  };

  const reader = (file: File, row: Row) => {
    const say = (text: string) => void faults.push({ file, line: row.line, text });
    return {
      say,
      number(col: string, low: number, high: number, whole = false): number {
        const raw = row.at[col].replace(/[$%\s]/g, "");
        const n = /^\d+(\.\d+)?$/.test(raw) ? Number(raw) : NaN;
        if (!(n >= low && n <= high) || (whole && !Number.isInteger(n))) {
          say(`${col} is "${row.at[col].slice(0, 30)}". It needs a ${whole ? "whole " : ""}number from ${low} to ${high.toLocaleString("en-US")}.`);
          return low;
        }
        return n;
      },
      name(col: string): string {
        if (!row.at[col] || row.at[col].length > 60) say(`${col} needs 1 to 60 characters.`);
        return row.at[col];
      },
      one<T extends string>(col: string, list: readonly T[]): T {
        const found = list.find((x) => x === row.at[col].toLowerCase());
        if (!found) say(`${col} is "${row.at[col].slice(0, 30)}". It must be ${list.join(" or ")}.`);
        return found ?? list[0];
      },
    };
  };

  const jobs: Job[] = [];
  const lines = new Map<string, number>();
  for (const row of table("launches")) {
    const r = reader("launches", row);
    const name = r.name("launch");
    if (lines.has(name)) r.say(`The launch "${name}" is listed twice.`);
    lines.set(name, row.line);
    if (!isDate(row.at.promised)) r.say(`promised is "${row.at.promised.slice(0, 30)}". It needs a date such as 2027-02-15.`);
    jobs.push({
      name, work: r.name("work"), signed: r.one("stage", ["signed", "pitch"]) === "signed",
      says: r.one<Says>("producer_says", ["green", "amber", "red"]),
      promised: isDate(row.at.promised) ? row.at.promised : "2027-01-01",
      fixed: r.one("date_type", ["fixed", "movable"]) === "fixed",
      fee: r.number("fee", 0, 50_000_000), lateCost: r.number("late_cost_per_week", 0, 5_000_000),
      roundDays: r.number("round_days", 1, 20, true), prepDays: r.number("prep_days", 0, 60, true),
      approvalDays: r.number("approval_days", 0, 60, true), planned: r.number("planned_rounds", 0, 20, true),
      need: NEEDS.map((c) => r.number(c, 0, 100)), parts: [],
    });
  }

  const owner = (r: ReturnType<typeof reader>, row: Row) => {
    const j = jobs.find((x) => x.name === row.at.launch);
    if (!j) r.say(`"${row.at.launch.slice(0, 60)}" is not a launch in the first table.`);
    return j;
  };
  for (const row of table("parts")) {
    const r = reader("parts", row);
    const j = owner(r, row);
    const name = r.name("part");
    if (j?.parts.some((p) => p.name === name)) r.say(`The part "${name}" is listed twice.`);
    const ways = { none: [], hold: ["hold"], check: ["check"], both: ["hold", "check"] } as Record<string, Way[]>;
    j?.parts.push({
      key: `${j.name} / ${name}`, name, bar: r.number("bar", 1, 99.9), outputs: r.number("outputs_per_week", 0, 1_000_000),
      minutes: r.number("check_minutes", 0, 480), share: r.number("fee_share", 0, 100),
      ways: ways[r.one("fallback", ["none", "hold", "check", "both"])], rounds: [],
    });
  }
  for (const row of table("tests")) {
    const r = reader("tests", row);
    const j = owner(r, row);
    if (!j) continue;
    const part = j.parts.find((p) => p.name === row.at.part);
    if (!part) {
      r.say(`"${row.at.part.slice(0, 60)}" is not a part of ${j.name} in the second table.`);
      continue;
    }
    const round = r.number("round", 1, 200, true);
    const passed = r.number("passed", 0, 1_000_000, true);
    const cases = r.number("cases", 1, 1_000_000, true);
    if (passed > cases) r.say("There are more cases passed than were run.");
    if (part.rounds.some((x) => x.round === round)) r.say(`Round ${round} of "${part.name}" is listed twice.`);
    part.rounds.push({ round, passed, cases });
  }
  for (const j of jobs) {
    j.parts.forEach((p) => p.rounds.sort((a, b) => a.round - b.round));
    if (j.signed && !j.parts.length && !faults.length) {
      faults.push({ file: "launches", line: lines.get(j.name)!, text: `${j.name} is signed but has no parts in the second table, so nothing says when it is good enough.` });
    }
  }
  for (const j of jobs) {
    if (faults.length || j.planned || (j.parts.length && j.parts.every((p) => forecast(p, 0).why !== "estimate"))) continue;
    faults.push({ file: "launches", line: lines.get(j.name)!, text: `${j.name} has work with fewer than two test rounds. Fill in planned_rounds, or it would look finished.` });
  }
  if (!jobs.some((j) => j.signed) && !faults.length) faults.push({ file: "launches", line: 2, text: "At least one launch must be signed." });

  const crew = { days: CRAFTS.map(() => 0), rate: CRAFTS.map(() => 0), lead: CRAFTS.map(() => 0) };
  const seen = new Set<string>();
  for (const row of table("crew")) {
    const r = reader("crew", row);
    const c = CRAFTS.findIndex((x) => x.toLowerCase() === row.at.craft.toLowerCase());
    if (c < 0) {
      r.say(`"${row.at.craft.slice(0, 60)}" is not a craft here. Use ${CRAFTS.join(", ")}.`);
      continue;
    }
    if (seen.has(CRAFTS[c])) r.say(`${CRAFTS[c]} is listed twice.`);
    seen.add(CRAFTS[c]);
    crew.days[c] = r.number("days_per_week", 0, 1_000);
    crew.rate[c] = r.number("freelance_day_rate", 0, 20_000);
    crew.lead[c] = r.number("starts_in_weeks", 0, 26, true);
  }
  const absent = CRAFTS.filter((c) => !seen.has(c));
  if (absent.length && !faults.length) faults.push({ file: "crew", line: 1, text: `No row for ${absent.join(", ")}. Write 0 days if you have none.` });
  return faults.length ? { studio: null, faults: faults.slice(0, MOST_FAULTS) } : { studio: { monday, jobs, crew }, faults: [] };
}
