import type { Arm, Data, Evidence, Incident, Pilot, Settings, Team, Work } from "./types";

export interface Tables { teams: string; work: string; pilots: string; incidents: string }
export type TableName = keyof Tables;
export interface Fault { table: TableName; line: number; text: string }

const MAX_WORK = 14, MAX_TEAMS = 8, MAX_ROWS = 2000, MAX_TEXT = 300_000;
interface Row { line: number; cells: string[] }

function split(text: string): Row[] | string {
  const src = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  const head = src.split("\n", 1)[0];
  const sep = head.includes("\t") ? "\t" : head.includes(";") && !head.includes(",") ? ";" : ",";
  const rows: Row[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const end = () => {
    cells.push(cell.trim());
    cell = "";
    if (cells.some((c) => c !== "")) rows.push({ line: start, cells });
    cells = [];
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && cell.trim() === "") { cell = ""; quoted = true; }
    else if (c === sep) { cells.push(cell.trim()); cell = ""; }
    else if (c === "\n") { end(); start = line; }
    else cell += c;
  }
  if (quoted) return `a quote is not closed (it starts in line ${start})`;
  end();
  return rows;
}

export function readTables(tables: Tables, settings: Settings): { ok: true; data: Data } | { ok: false; errors: Fault[] } {
  const errors: Fault[] = [];

  function table<T>(name: TableName, columns: string[], limit: number, what: string, make: (get: Getter, line: number) => T, extra: string[] = []): { line: number; v: T }[] {
    const bad = (line: number, text: string) => { errors.push({ table: name, line, text }); };
    if (tables[name].length > MAX_TEXT) { bad(1, `the table is longer than ${MAX_TEXT} characters`); return []; }
    const rows = split(tables[name]);
    if (typeof rows === "string") { bad(1, rows); return []; }
    if (!rows.length) { bad(1, "the table is empty"); return []; }
    const head = rows[0].cells.map((c) => c.toLowerCase());
    const missing = [...columns, ...extra].filter((c) => !head.includes(c.toLowerCase()));
    if (missing.length) { missing.forEach((c) => bad(1, `the column "${c}" is missing`)); return []; }
    if (rows.length - 1 > limit) { bad(1, `at most ${limit} ${what}, this has ${rows.length - 1}`); return []; }
    return rows.slice(1).map(({ line, cells }) => {
      const raw = (c: string) => cells[head.indexOf(c.toLowerCase())] ?? "";
      const get: Getter = {
        raw,
        name(c, empty = false) {
          const v = raw(c);
          if (!v && !empty) bad(line, `${c} is empty`);
          else if (v.length > 60) bad(line, `${c} is longer than 60 characters`);
          else if (v === "__proto__") bad(line, `"${v}" cannot be used as a name`);
          return v === "__proto__" ? "" : v;
        },
        num(c, min, max, whole = false) {
          const v = raw(c).replace(/[$%\s]/g, "");
          const n = v === "" ? 0 : /^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(v) ? Number(v.replace(/,/g, "")) : /^-?(\d+\.?\d*|\.\d+)$/.test(v) ? Number(v) : NaN;
          if (Number.isNaN(n)) { bad(line, `${c}: "${raw(c).slice(0, 30)}" is not a number`); return min; }
          if (n < min || n > max) { bad(line, `${c} must be from ${min} to ${max}`); return min; }
          if (whole && !Number.isInteger(n)) { bad(line, `${c} must be a whole number`); return min; }
          return n;
        },
        bad: (text) => bad(line, text),
      };
      return { line, v: make(get, line) };
    });
  }
  const twice = (name: TableName, rows: { line: number; v: string }[]) => {
    const seen = new Set<string>();
    for (const r of rows) {
      if (r.v && seen.has(r.v)) errors.push({ table: name, line: r.line, text: `"${r.v}" is there twice` });
      seen.add(r.v);
    }
  };

  const teams = table<Team>("teams", ["team", "engineers", "keep_running_weeks"], MAX_TEAMS, "teams", (g) => ({
    name: g.name("team"), engineers: g.num("engineers", 0, 1000), runWeeks: g.num("keep_running_weeks", 0, 50000),
  }));
  twice("teams", teams.map((t) => ({ line: t.line, v: t.v.name })));
  const names = teams.map((t) => t.v.name);
  if (!names.length) return { ok: false, errors };

  const work = table<Work>("work",
    ["work", "sponsor", "claimed_per_year", "evidence", "cash_once", "cash_per_year", "quarters", "due_by_quarter", "option_of", "needs", "fixes_cause", "removes_percent"],
    MAX_WORK, "pieces of work", (g) => {
      const evidence = (g.raw("evidence").toLowerCase() || "estimate") as Evidence;
      if (!["estimate", "finance", "pilot"].includes(evidence)) g.bad(`evidence must be estimate, finance or pilot, not "${g.raw("evidence").slice(0, 30)}"`);
      const quarters = g.raw("quarters") ? g.num("quarters", 1, 2, true) : 1;
      const mustBy = g.num("due_by_quarter", 0, 2, true);
      if (quarters === 2 && mustBy === 1) g.bad("a job that takes two quarters cannot be due by quarter 1");
      const fixes = g.name("fixes_cause", true), removes = g.num("removes_percent", 0, 100);
      if (removes && !fixes) g.bad("removes_percent is set, but fixes_cause is empty");
      const weeks = Object.fromEntries(names.map((t) => [t, g.num(t, 0, 10000)]));
      if (!Object.values(weeks).some((n) => n > 0)) g.bad("no team has any weeks for it");
      return {
        name: g.name("work"), sponsor: g.name("sponsor", true), claim: g.num("claimed_per_year", 0, 1e9), evidence,
        cashOnce: g.num("cash_once", 0, 1e9), cashYear: g.num("cash_per_year", 0, 1e9), quarters: quarters as 1 | 2,
        mustBy: mustBy as 0 | 1 | 2, optionOf: g.name("option_of", true), needs: g.name("needs", true), fixes, removes, weeks,
      };
    }, names.filter(Boolean));
  twice("work", work.map((w) => ({ line: w.line, v: w.v.name })));
  const titles = new Set(work.map((w) => w.v.name));

  const pilots = table<Pilot>("pilots",
    ["work", ...["without", "with"].flatMap((a) => ["cases", "minutes", "sd", "errors"].map((c) => `${a}_${c}`)), "cases_per_year", "dollars_per_hour", "cost_per_error", "tool_cost_per_case"],
    MAX_WORK, "pilots", (g) => {
      const arm = (a: string): Arm => {
        const files = g.num(`${a}_cases`, 1, 1e6, true), errors = g.num(`${a}_errors`, 0, 1e6, true);
        if (errors > files) g.bad(`${a}_errors is higher than ${a}_cases`);
        return { files, minutes: g.num(`${a}_minutes`, 0, 1e5), sd: g.num(`${a}_sd`, 0, 1e5), errors };
      };
      const name = g.name("work");
      if (name && work.length && !titles.has(name)) g.bad(`there is no work called "${name}"`);
      return {
        work: name, without: arm("without"), withTool: arm("with"), casesYear: g.num("cases_per_year", 1, 1e8),
        dollarsHour: g.num("dollars_per_hour", 0, 10000), costError: g.num("cost_per_error", 0, 1e7), costCase: g.num("tool_cost_per_case", 0, 1e5),
      };
    });
  twice("pilots", pilots.map((p) => ({ line: p.line, v: p.v.work })));

  const incidents = table<Incident>("incidents", ["incident", "date", "showed_in", "cause", "team", "engineer_hours", "funding_stopped_hours"], MAX_ROWS, "lines", (g) => {
    const team = g.name("team");
    if (team && !names.includes(team)) g.bad(`there is no team "${team}"`);
    return {
      id: g.name("incident"), date: g.name("date", true), showedIn: g.name("showed_in"), cause: g.name("cause"), team,
      hours: g.num("engineer_hours", 0, 10000), stopped: g.num("funding_stopped_hours", 0, 2200),
    };
  });
  const stopped = new Map<string, number>();
  for (const { line, v } of incidents) {
    if (stopped.has(v.id) && stopped.get(v.id) !== v.stopped) errors.push({ table: "incidents", line, text: `${v.id} has two different numbers of hours with funding stopped` });
    else stopped.set(v.id, v.stopped);
  }

  const provides = (need: string) => work.filter((w) => w.v.name === need || w.v.optionOf === need).map((w) => w.v);
  for (const { line, v } of work) {
    if (v.needs && !provides(v.needs).length) errors.push({ table: "work", line, text: `needs "${v.needs}", which is no work and no option group` });
    if (v.evidence === "pilot" && !pilots.some((p) => p.v.work === v.name)) errors.push({ table: "work", line, text: 'evidence is "pilot", but the pilots table has no line for it' });
    const seen = new Set<Work>(), todo = [v];
    while (todo.length) for (const n of provides(todo.pop()!.needs || "\0")) if (!seen.has(n)) { seen.add(n); todo.push(n); }
    if (seen.has(v)) errors.push({ table: "work", line, text: `"${v.name}" and what it needs wait for each other` });
  }
  if (errors.length) return { ok: false, errors };
  return { ok: true, data: { teams: teams.map((t) => t.v), work: work.map((w) => w.v), pilots: pilots.map((p) => p.v), incidents: incidents.map((i) => i.v), settings } };
}

const cell = (v: string | number) => (/[",;\t\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
const lines = (rows: (string | number)[][]) => rows.map((r) => r.map(cell).join(",")).join("\n") + "\n";

export function writeTables(d: Data): Tables {
  const names = d.teams.map((t) => t.name);
  return {
    teams: lines([["team", "engineers", "keep_running_weeks"], ...d.teams.map((t) => [t.name, t.engineers, t.runWeeks])]),
    work: lines([
      ["work", "sponsor", "claimed_per_year", "evidence", "cash_once", "cash_per_year", "quarters", "due_by_quarter", "option_of", "needs", "fixes_cause", "removes_percent", ...names],
      ...d.work.map((w) => [w.name, w.sponsor, w.claim, w.evidence, w.cashOnce, w.cashYear, w.quarters, w.mustBy || "", w.optionOf, w.needs, w.fixes, w.removes || "", ...names.map((n) => w.weeks[n] ?? 0)]),
    ]),
    pilots: lines([
      ["work", "without_cases", "without_minutes", "without_sd", "without_errors", "with_cases", "with_minutes", "with_sd", "with_errors", "cases_per_year", "dollars_per_hour", "cost_per_error", "tool_cost_per_case"],
      ...d.pilots.map((p) => [p.work, ...[p.without, p.withTool].flatMap((a) => [a.files, a.minutes, a.sd, a.errors]), p.casesYear, p.dollarsHour, p.costError, p.costCase]),
    ]),
    incidents: lines([
      ["incident", "date", "showed_in", "cause", "team", "engineer_hours", "funding_stopped_hours"],
      ...d.incidents.map((i) => [i.id, i.date, i.showedIn, i.cause, i.team, i.hours, i.stopped]),
    ]),
  };
}

interface Getter {
  raw(c: string): string;
  name(c: string, empty?: boolean): string;
  num(c: string, min: number, max: number, whole?: boolean): number;
  bad(text: string): void;
}
