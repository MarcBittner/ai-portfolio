import { DEFAULT_RULES, HORIZON, LAST_START, type Level, type Plan, type Role, type Rules } from "./model";
import { PLACES, addWeeks, fridayIso, parseDate, weekOf } from "./time";

export type Tables = Record<"teams" | "people" | "starts" | "dates", string>;
export const LIMITS = { teams: 8, people: 200, starts: 120, dates: 24, startsPerTeam: 24, seniorsPerTeam: 12, name: 60, characters: 60_000 };

const COLUMNS: Record<keyof Tables, string[]> = {
  teams: ["team", "upkeep"],
  people: ["id", "team", "role", "level", "place", "cleared", "last_day"],
  starts: ["id", "team", "role", "level", "place", "cleared", "start", "signed"],
  dates: ["id", "name", "team", "due", "engineer_weeks", "cleared", "held"],
};
const TITLES: Record<keyof Tables, string> = { teams: "Teams", people: "People today", starts: "Planned starts", dates: "Promised dates" };

/** Splits one line; quotes may hold the separator. Pasted spreadsheet rows use tabs. */
function cells(line: string, by: string): string[] {
  const out = [""];
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"' && quoted && line[i + 1] === '"') out[out.length - 1] += line[++i];
    else if (c === '"') quoted = !quoted;
    else if (c === by && !quoted) out.push("");
    else out[out.length - 1] += c;
  }
  return out.map((x) => x.trim());
}

const quote = (x: string | number) => (/[",\t]/.test(String(x)) ? `"${String(x).replaceAll('"', '""')}"` : String(x));

export function readPlan(tables: Tables, monday: string, targetWeek: number, rules: Rules = DEFAULT_RULES): { plan: Plan | null; errors: string[] } {
  const errors: string[] = [];
  const first = parseDate(monday);
  if (first === null || new Date(first).getUTCDay() !== 1) return { plan: null, errors: ["The plan has to begin on a Monday, written as 2027-01-04."] };

  type Row = { at: string; get: (column: string) => string };
  const rows = (table: keyof Tables): Row[] => {
    const text = tables[table];
    if (text.length > LIMITS.characters) {
      errors.push(`${TITLES[table]}: the text is longer than ${LIMITS.characters} characters.`);
      return [];
    }
    const lines = text.split(/\r?\n/).map((line, i) => ({ line, n: i + 1 })).filter((x) => x.line.trim());
    if (!lines.length) {
      errors.push(`${TITLES[table]}: this is empty. The first line has to be ${COLUMNS[table].join(",")}`);
      return [];
    }
    const by = lines[0].line.includes("\t") ? "\t" : ",";
    const head = cells(lines[0].line.replace(/^\uFEFF/, ""), by).map((h) => h.toLowerCase().replaceAll(" ", "_"));
    const missing = COLUMNS[table].filter((c) => !head.includes(c) && c !== "last_day");
    if (missing.length) {
      errors.push(`${TITLES[table]}, line ${lines[0].n}: the column ${missing.join(", ")} is missing.`);
      return [];
    }
    if (table === "teams" && lines.length === 1) {
      errors.push("Teams: this needs at least one team under the column names.");
      return [];
    }
    if (lines.length - 1 > LIMITS[table]) {
      errors.push(`${TITLES[table]}: ${lines.length - 1} rows, and this page takes at most ${LIMITS[table]}.`);
      return [];
    }
    return lines.slice(1).map(({ line, n }) => {
      const values = cells(line, by);
      return { at: `${TITLES[table]}, line ${n}`, get: (c) => values[head.indexOf(c)] ?? "" };
    });
  };

  const yes = (r: Row, column: string) => {
    const v = r.get(column).toLowerCase();
    if (!["yes", "no", "true", "false"].includes(v)) errors.push(`${r.at}: ${column} has to be yes or no, not “${short(v)}”.`);
    return v === "yes" || v === "true";
  };
  const oneOf = <T extends string>(r: Row, column: string, allowed: readonly T[]): T => {
    const v = r.get(column);
    const found = allowed.find((a) => a.toLowerCase() === v.toLowerCase());
    if (!found) errors.push(`${r.at}: ${column} “${short(v)}” is not one of ${allowed.join(", ")}.`);
    return found ?? allowed[0];
  };
  const amount = (r: Row, column: string, least: number, most: number) => {
    const v = Number(r.get(column));
    if (r.get(column) === "" || !Number.isFinite(v) || v < least || v > most) errors.push(`${r.at}: ${column} has to be a number from ${least} to ${most}.`);
    return v;
  };
  const week = (r: Row, column: string, most: number) => {
    const date = parseDate(r.get(column));
    if (date === null) {
      errors.push(`${r.at}: ${column} “${short(r.get(column))}” is not a date like 2027-04-05.`);
      return 0;
    }
    const w = weekOf(monday, date);
    if (w < 0 || w > most) errors.push(`${r.at}: ${column} has to be between ${monday} and ${fridayIso(monday, most)}.`);
    return w;
  };
  const seen = new Set<string>();
  const name = (r: Row, column: string, unique: boolean) => {
    const v = r.get(column);
    if (!v) errors.push(`${r.at}: ${column} is empty.`);
    else if (v.length > LIMITS.name) errors.push(`${r.at}: ${column} is longer than ${LIMITS.name} characters.`);
    else if (unique && seen.has(v)) errors.push(`${r.at}: ${column} “${v}” is used twice.`);
    if (unique) seen.add(v);
    return v;
  };

  const teams = rows("teams").map((r) => ({ name: name(r, "team", true), upkeep: amount(r, "upkeep", 0, 50) }));
  const teamNames = teams.map((t) => t.name);
  const teamOf = (r: Row) => (teamNames.length ? oneOf(r, "team", teamNames) : "");
  const roles: readonly Role[] = ["engineer", "manager"];
  const levels: readonly Level[] = ["senior", "mid", "junior"];
  const places = Object.keys(PLACES);
  const seat = (r: Row) => ({
    id: name(r, "id", true), team: teamOf(r), role: oneOf(r, "role", roles), level: oneOf(r, "level", levels),
    place: oneOf(r, "place", places), cleared: yes(r, "cleared"),
  });
  const people = rows("people").map((r) => ({ ...seat(r), leaves: r.get("last_day") ? week(r, "last_day", HORIZON) + 1 : null }));
  const starts = rows("starts").map((r) => ({ ...seat(r), week: week(r, "start", LAST_START), signed: yes(r, "signed") }));
  const commitments = rows("dates").map((r) => ({
    id: name(r, "id", true), name: name(r, "name", false), team: teamOf(r), due: week(r, "due", HORIZON - 1),
    effort: amount(r, "engineer_weeks", 0.5, 5000), cleared: yes(r, "cleared"), held: yes(r, "held"),
  }));
  for (const t of teamNames) {
    const n = starts.filter((s) => s.team === t).length;
    if (n > LIMITS.startsPerTeam) errors.push(`Planned starts: ${t} has ${n}, and this page takes at most ${LIMITS.startsPerTeam} a team.`);
    const seniors = people.filter((p) => p.team === t && p.role === "engineer" && p.level === "senior").length;
    if (seniors > LIMITS.seniorsPerTeam) errors.push(`People today: ${t} has ${seniors} senior engineers, and this page takes at most ${LIMITS.seniorsPerTeam} a team.`);
  }
  if (errors.length) return { plan: null, errors };
  return { plan: { monday, targetWeek, teams, people, starts, commitments, rules }, errors };
}

const short = (v: string) => (v.length > 40 ? `${v.slice(0, 40)}…` : v);

/** The plan as four tables that readPlan takes back. */
export function writePlan(plan: Plan): Tables {
  const yn = (b: boolean) => (b ? "yes" : "no");
  const table = (key: keyof Tables, rows: (string | number)[][]) => [COLUMNS[key], ...rows].map((r) => r.map(quote).join(",")).join("\n");
  return {
    teams: table("teams", plan.teams.map((t) => [t.name, t.upkeep])),
    people: table("people", plan.people.map((p) => [p.id, p.team, p.role, p.level, p.place, yn(p.cleared), p.leaves === null ? "" : fridayIso(plan.monday, p.leaves - 1)])),
    starts: table("starts", plan.starts.map((s) => [s.id, s.team, s.role, s.level, s.place, yn(s.cleared), addWeeks(plan.monday, s.week), yn(s.signed)])),
    dates: table("dates", plan.commitments.map((c) => [c.id, c.name, c.team, fridayIso(plan.monday, c.due), c.effort, yn(c.cleared), yn(c.held)])),
  };
}
