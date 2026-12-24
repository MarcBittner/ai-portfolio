import { parseCsv, toCsv } from "./csv";
import { isDate, isStamp, isWorkday, workdays } from "./days";
import { matches, NETWORK_LANE } from "./evidence";
import type { Certificate, Data, Rules } from "./types";

export const LIMITS = { gates: 6, people: 10, tests: 12, points: 4000, parts: 400, changes: 200, lanes: 5, days: 60 };
export type TableName = "gates" | "tests" | "parts" | "points" | "changes" | "people";

export const COLUMNS: Record<TableName, string[]> = {
  gates: ["id", "name", "level", "date", "crew_rate", "mobilise", "notice_days", "late_day"],
  tests: ["gate", "id", "name", "hours", "after", "needs"],
  parts: ["gate", "id", "what", "lane", "behind", "address"],
  points: ["gate", "id", "on", "what", "kind", "low", "high", "unit", "result", "field", "screen", "checked_on", "signed_by", "cosigned_by"],
  changes: ["gate", "id", "on", "made_on", "what", "touched", "compare"],
  people: ["id", "home", "hours", "certified", "training", "send_to"],
};
const MAY_MISS: Partial<Record<TableName, string[]>> = {
  points: ["cosigned_by", "unit"], people: ["send_to", "training"], parts: ["address", "what"], changes: ["what"], tests: ["after"],
};

const certText = (c: Certificate[]) => c.map((x) => (x.since ? `${x.lane}@${x.since}` : x.lane)).join(" ");
const list = (s: string) => s.split(/[\s;]+/).filter(Boolean);

export function writeTable(d: Data, t: TableName): string {
  const rows: Record<TableName, () => (string | number)[][]> = {
    gates: () => d.gates.map((g) => [g.id, g.name, g.level, g.date, g.crewRate, g.mobilise, g.noticeDays, g.lateDay]),
    tests: () => d.tests.map((x) => [x.gate, x.id, x.name, x.hours, x.after.join(" "), x.needs.join(" ")]),
    parts: () => d.parts.map((p) => [p.gate, p.id, p.what, p.lane, p.behind, p.address]),
    points: () => d.points.map((p) => [p.gate, p.id, p.on, p.what, p.kind, ...(p.kind === "analog" ? [p.low, p.high] : ["", ""]), p.unit, p.result, p.field, p.screen, p.checkedOn, p.signedBy, p.cosignedBy]),
    changes: () => d.changes.map((c) => [c.gate, c.id, c.on, c.madeOn, c.what, c.touched.join(" "), c.compare ? "yes" : "no"]),
    people: () => d.people.map((p) => [p.id, p.home, p.hours, certText(p.certified), p.training.join(" "), p.sendTo]),
  };
  return toCsv([COLUMNS[t], ...rows[t]()]);
}

export class Problems extends Error {
  constructor(readonly list: string[]) { super(list.join("\n")); }
}

/** Reads all six tables as one set, because they name each other. Throws every problem found, with its table and line. */
export function readTables(d: Data, texts: Record<TableName, string>): Data {
  const next = { ...d }, problems: string[] = [];
  for (const t of Object.keys(COLUMNS) as TableName[]) {
    try { Object.assign(next, { [t]: readRows(t, texts[t]) }); } catch (e) {
      if (!(e instanceof Problems)) throw e;
      problems.push(...e.list.map((m) => `${t}: ${m}`));
    }
  }
  if (!problems.length) problems.push(...check(next));
  if (problems.length) throw new Problems(problems);
  return next;
}

function readRows(t: TableName, text: string) {
  let rows: ReturnType<typeof parseCsv>;
  try { rows = parseCsv(text); } catch (e) { throw new Problems([(e as Error).message]); }
  if (!rows.length) throw new Problems(["The table is empty."]);
  const head = rows[0].cells.map((c) => c.toLowerCase().replaceAll(" ", "_"));
  const missing = COLUMNS[t].filter((c) => !head.includes(c) && !MAY_MISS[t]?.includes(c));
  if (missing.length) throw new Problems([`Missing column: ${missing.join(", ")}. The first line must name the columns.`]);
  const problems: string[] = [];
  const read = rows.slice(1).map(({ line, cells }) => {
    if (cells.length > head.length) problems.push(`Line ${line}: more values than columns. Put a value with a comma in quotes.`);
    const get = (c: string) => cells[head.indexOf(c)] ?? "";
    const say = (m: string) => problems.push(`Line ${line}: ${m}`);
    const n = (c: string) => {
      const v = get(c), x = Number(v);
      if (v === "" || !Number.isFinite(x)) { say(`${c} must be a number, not "${v}".`); return 0; }
      return x;
    };
    const oneOf = <T extends string>(c: string, all: T[]): T => {
      const v = get(c).toLowerCase() as T;
      if (!all.includes(v)) say(`${c} must be ${all.map((a) => a || "empty").join(" or ")}, not "${v}".`);
      return v;
    };
    switch (t) {
      case "gates": return { id: get("id"), name: get("name"), level: get("level"), date: get("date"), crewRate: n("crew_rate"), mobilise: n("mobilise"), noticeDays: n("notice_days"), lateDay: n("late_day") };
      case "tests": return { gate: get("gate"), id: get("id"), name: get("name"), hours: n("hours"), after: list(get("after")), needs: list(get("needs")) };
      case "parts": return { gate: get("gate"), id: get("id"), what: get("what"), lane: get("lane"), behind: get("behind"), address: get("address") };
      case "points": {
        const kind = oneOf("kind", ["analog", "state"]);
        return {
          gate: get("gate"), id: get("id"), on: get("on"), what: get("what"), kind, low: kind === "analog" ? n("low") : 0, high: kind === "analog" ? n("high") : 0,
          unit: get("unit"), result: oneOf("result", ["pass", "fail", ""]), field: get("field"), screen: get("screen"), checkedOn: get("checked_on"), signedBy: get("signed_by"), cosignedBy: get("cosigned_by"),
        };
      }
      case "changes": return { gate: get("gate"), id: get("id"), on: get("on"), madeOn: get("made_on"), what: get("what"), touched: list(get("touched")), compare: oneOf("compare", ["yes", "no"]) === "yes" };
      case "people": return {
        id: get("id"), home: get("home"), hours: n("hours"), training: list(get("training")), sendTo: get("send_to"),
        certified: list(get("certified")).map((c) => { const [lane, since = ""] = c.split("@"); return { lane, since }; }),
      };
    }
  });
  if (problems.length) throw new Problems(problems);
  return read;
}

const RULE_LIMITS: Record<keyof Rules, [number, number, string]> = {
  tolerancePct: [0, 20, "Allowed difference"], recheckMinutes: [1, 480, "Minutes for a recheck"], setupHours: [0, 40, "Set-up hours"],
  fixHours: [0, 80, "Hours for a correction"], traineePace: [0, 1, "Pace of a trainee"], travelDays: [0, 10, "Travel days"], travelCost: [0, 1e6, "Travel cost"],
};

/** Everything the planner relies on. Returns the problems in plain words; an empty list means the data can be used. */
export function check(d: Data): string[] {
  const out: string[] = [];
  if (!isDate(d.today) || !isWorkday(d.today)) return ["Today must be a working day, written as YYYY-MM-DD."];
  for (const [k, [lo, hi, name]] of Object.entries(RULE_LIMITS) as [keyof Rules, [number, number, string]][]) {
    if (!Number.isFinite(d.rules[k]) || d.rules[k] < lo || d.rules[k] > hi) out.push(`${name} must be from ${lo} to ${hi}.`);
  }
  if (!d.gates.length) return ["There must be at least one gate."];
  for (const t of ["gates", "people", "points", "parts", "changes"] as const) {
    if (d[t].length > LIMITS[t]) out.push(`At most ${LIMITS[t]} ${t}, not ${d[t].length}.`);
  }
  if (out.length) return out;

  const twice = (what: string, keys: string[]) => {
    const seen = new Set<string>();
    for (const k of keys) { if (seen.has(k)) out.push(`${what} ${k} is there twice.`); seen.add(k); }
  };
  const id = (what: string, s: string) => { if (!/^[^\s,;*@]{1,40}$/.test(s)) out.push(`${what} "${s}" needs an id of 1 to 40 characters without spaces, commas or stars.`); };
  twice("Gate", d.gates.map((g) => g.id));
  twice("Person", d.people.map((p) => p.id));
  for (const t of ["tests", "parts", "points", "changes"] as const) {
    twice(t === "changes" ? "Change" : t === "parts" ? "Part" : t === "points" ? "Point" : "Test", d[t].map((x) => `${x.gate} ${x.id}`));
    for (const x of d[t]) if (!d.gates.some((g) => g.id === x.gate)) out.push(`${x.id}: there is no gate "${x.gate}".`);
  }
  if (out.length) return out;

  for (const g of d.gates) {
    id("Gate", g.id);
    if (!isDate(g.date) || !isWorkday(g.date)) { out.push(`Gate ${g.id}: the date must be a working day, written as YYYY-MM-DD.`); continue; }
    if (g.date < d.today) out.push(`Gate ${g.id}: ${g.date} is before today, ${d.today}.`);
    else if (workdays(d.today, g.date) > LIMITS.days) out.push(`Gate ${g.id}: the date is more than ${LIMITS.days} working days away.`);
    if ([g.crewRate, g.mobilise, g.noticeDays, g.lateDay].some((x) => x < 0 || x > 1e8)) out.push(`Gate ${g.id}: costs and notice must be from 0 to 100,000,000.`);
    if (!Number.isInteger(g.noticeDays)) out.push(`Gate ${g.id}: notice_days must be a whole number.`);

    const parts = new Map(d.parts.filter((p) => p.gate === g.id).map((p) => [p.id, p]));
    const points = d.points.filter((p) => p.gate === g.id), tests = d.tests.filter((t) => t.gate === g.id);
    for (const p of parts.values()) {
      id("Part", p.id);
      if (!p.lane || /[\s;@]/.test(p.lane)) out.push(`Part ${p.id}: lane must be one word.`);
      if (p.behind && !parts.has(p.behind)) out.push(`Part ${p.id}: behind names "${p.behind}", which is not a part of gate ${g.id}.`);
      const path = new Set<string>();
      for (let at = p.id; at; at = parts.get(at)?.behind ?? "") {
        if (path.has(at)) { out.push(`Part ${p.id}: the path to the screen runs in a circle.`); break; }
        path.add(at);
      }
    }
    for (const p of points) {
      id("Point", p.id);
      if (!parts.has(p.on)) out.push(`Point ${p.id}: "${p.on}" is not a part of gate ${g.id}.`);
      if (p.kind === "analog" && !(p.high > p.low)) out.push(`Point ${p.id}: high must be above low.`);
      if (p.kind === "analog" && [p.field, p.screen].some((v) => v.trim() && !Number.isFinite(Number(v)))) out.push(`Point ${p.id}: field and screen must be numbers.`);
      if (p.result && !isStamp(p.checkedOn)) out.push(`Point ${p.id}: checked_on must be YYYY-MM-DD, or YYYY-MM-DD HH:MM.`);
      else if (p.result && p.checkedOn.slice(0, 10) > d.today) out.push(`Point ${p.id}: the check is dated after today, ${d.today}.`);
    }
    for (const c of d.changes.filter((x) => x.gate === g.id)) {
      id("Change", c.id);
      if (!parts.has(c.on)) out.push(`Change ${c.id}: "${c.on}" is not a part of gate ${g.id}.`);
      if (!isStamp(c.madeOn)) out.push(`Change ${c.id}: made_on must be YYYY-MM-DD, or YYYY-MM-DD HH:MM.`);
      else if (c.madeOn.slice(0, 10) > d.today) out.push(`Change ${c.id}: dated after today. The log is for changes already made.`);
      if (c.compare && !c.touched.length) out.push(`Change ${c.id}: a compare is on file, so touched must name the points.`);
      const lost = c.touched.filter((x) => !points.some((p) => p.id === x));
      if (lost.length) out.push(`Change ${c.id}: ${lost.join(", ")} is not a point of gate ${g.id}.`);
    }
    if (!tests.length) out.push(`Gate ${g.id} has no tests.`);
    if (tests.length > LIMITS.tests) out.push(`Gate ${g.id}: at most ${LIMITS.tests} tests, not ${tests.length}.`);
    const done = new Set<string>();
    for (let again = true; again;) {
      again = false;
      for (const t of tests) if (!done.has(t.id) && t.after.every((a) => done.has(a))) { done.add(t.id); again = true; }
    }
    for (const t of tests) {
      id("Test", t.id);
      if (!(t.hours > 0 && t.hours <= 200)) out.push(`Test ${t.id}: hours must be above 0 and at most 200.`);
      const unknown = t.after.filter((a) => !tests.some((x) => x.id === a));
      if (unknown.length) out.push(`Test ${t.id}: after names ${unknown.join(", ")}, which is not a test of gate ${g.id}.`);
      else if (!done.has(t.id)) out.push(`Test ${t.id}: the order of tests runs in a circle.`);
      if (!t.needs.length) out.push(`Test ${t.id}: needs must name at least one point.`);
      for (const n of t.needs) if (!points.some((p) => matches(n, p.id))) out.push(`Test ${t.id}: no point of gate ${g.id} matches ${n}.`);
    }
  }
  for (const p of d.people) {
    id("Person", p.id);
    if (!(p.hours >= 0 && p.hours <= 16)) out.push(`${p.id}: hours a day must be from 0 to 16.`);
    for (const [c, v] of [["home", p.home], ["send_to", p.sendTo]]) if (v && !d.gates.some((g) => g.id === v)) out.push(`${p.id}: ${c} names "${v}", which is not a gate.`);
    for (const c of p.certified) if (c.since && !isDate(c.since)) out.push(`${p.id}: write a certificate as LANE or LANE@YYYY-MM-DD.`);
  }
  const lanes = new Set([NETWORK_LANE, ...d.parts.map((p) => p.lane)]);
  if (lanes.size > LIMITS.lanes) out.push(`At most ${LIMITS.lanes} lanes, ${NETWORK_LANE} included, not ${lanes.size}.`);
  return out;
}
