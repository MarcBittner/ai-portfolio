import { type Firm, type Plan, type Step, mondayOf, toDay } from "./engine";

export const MAX_FIRMS = 14;
export const COLUMNS = ["name", "staff", "client files", "closes", "busy from", "busy to", "connect by", "done"] as const;
const ISO = /^\d{4}-\d{2}-\d{2}$/;

export const isDate = (v: string): boolean => {
  const day = ISO.test(v) ? Date.parse(`${v}T00:00:00Z`) : NaN;
  return !Number.isNaN(day) && new Date(day).toISOString().slice(0, 10) === v && v >= "2000-01-01" && v < "2100-01-01";
};

/** A spreadsheet in the United States copies 15 February as 2/15/2027. */
const toIso = (v: string): string => {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(v);
  return m ? `${m[3]}-${m[1].padStart(2, "0")}-${m[2].padStart(2, "0")}` : v;
};

const cell = (v: string | number): string => (/[",\n]/.test(String(v)) ? `"${String(v).replaceAll('"', '""')}"` : String(v));
export const writeList = (firms: Firm[]): string =>
  [COLUMNS.join(","), ...firms.map((f) => [f.name, f.staff, f.files, f.closes, f.freezeFrom, f.freezeTo, f.connectBy, f.done.join(" ")].map(cell).join(","))].join("\n");

function rows(text: string): { line: number; cells: string[] }[] {
  const mark = (text.split("\n", 1)[0] ?? "").includes("\t") ? "\t" : ",";
  const out: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], now = "", quoted = false, line = 1, from = 1;
  const end = () => {
    cells.push(now.trim());
    if (cells.some(Boolean)) out.push({ line: from, cells });
    cells = [];
    now = "";
    from = line + 1;
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { now += '"'; i++; } else if (c === '"') quoted = false;
      else { now += c; if (c === "\n") line++; }
    } else if (c === '"' && !now.trim()) { quoted = true; now = ""; } else if (c === mark) { cells.push(now.trim()); now = ""; } else if (c === "\n") { end(); line++; } else if (c !== "\r") now += c;
  }
  end();
  return out;
}

/** What is wrong with one firm, in words a person can act on. */
export function firmProblems(f: Firm): string[] {
  const out: string[] = [];
  if (!f.name.trim()) out.push("the name is missing");
  if (!Number.isInteger(f.staff) || f.staff < 1 || f.staff > 5000) out.push("staff must be a whole number from 1 to 5000");
  if (!Number.isInteger(f.files) || f.files < 0 || f.files > 10_000_000) out.push("client files must be a whole number from 0 to 10,000,000");
  if (!isDate(f.closes)) out.push("closes must be a date such as 2027-02-15 or 2/15/2027");
  if (Boolean(f.freezeFrom) !== Boolean(f.freezeTo)) out.push("busy from and busy to go together");
  else if (f.freezeFrom) {
    if (!isDate(f.freezeFrom) || !isDate(f.freezeTo)) out.push("the busy season needs two dates such as 2027-02-01");
    else if (f.freezeTo < f.freezeFrom) out.push("the busy season ends before it starts");
    else if (toDay(f.freezeTo) - toDay(f.freezeFrom) > 300) out.push("the busy season is longer than 300 days");
  }
  if (f.connectBy && !isDate(f.connectBy)) out.push("connect by must be a date, or empty");
  return out;
}

export function planProblems(plan: Plan): string[] {
  const out: string[] = [];
  if (!isDate(plan.start)) return ["The planning date is not a date."];
  if (plan.hours.some((h) => !(h >= 0 && h <= 2000)) || plan.extra.some((h) => !(h >= 0 && h <= 2000))) out.push("Hours a week must be from 0 to 2000.");
  if (!plan.firms.length) out.push("The list has no firm.");
  if (plan.firms.length > MAX_FIRMS) out.push(`The list has ${plan.firms.length} firms. The limit is ${MAX_FIRMS}.`);
  for (const f of plan.firms) {
    const p = firmProblems(f);
    if (p.length) out.push(`${f.name || "A firm"}: ${p.join("; ")}.`);
    else if (toDay(f.closes) - toDay(mondayOf(plan.start)) > 366) out.push(`${f.name}: closes more than a year after the planning date.`);
  }
  for (const s of plan.steps) if (!(s.base >= 0 && s.base <= 1000 && s.perStaff >= 0 && s.perStaff <= 100)) out.push(`${s.name}: hours must be from 0 to 1000, and hours per person from 0 to 100.`);
  return out;
}

export function readList(text: string, steps: Step[]): { firms: Firm[]; problems: string[] } {
  const all = rows(text);
  const problems: string[] = [];
  if (!all.length) return { firms: [], problems: ["The list is empty."] };
  const head = all[0].cells.map((c) => c.toLowerCase().replaceAll("_", " "));
  const at = Object.fromEntries(COLUMNS.map((c) => [c, head.indexOf(c)]));
  const missing = COLUMNS.slice(0, 4).filter((c) => at[c] < 0);
  if (missing.length) return { firms: [], problems: [`The first line must name the columns. Missing: ${missing.join(", ")}.`] };
  if (all.length - 1 > MAX_FIRMS) return { firms: [], problems: [`The list has ${all.length - 1} firms. The limit is ${MAX_FIRMS}.`] };
  const known = steps.map((s) => s.id);
  const seen = new Set<string>();
  const firms = all.slice(1).map(({ line, cells }, i): Firm => {
    const get = (c: (typeof COLUMNS)[number]) => (at[c] < 0 ? "" : cells[at[c]] ?? "");
    const num = (v: string) => (/^\d{1,3}(,\d{3})+$|^\d+$/.test(v) ? Number(v.replaceAll(",", "")) : NaN);
    const done = get("done").toLowerCase().split(/[\s;,]+/).filter(Boolean);
    const f: Firm = {
      id: `f${i + 1}`, name: get("name").slice(0, 60), staff: num(get("staff")), files: num(get("client files")), closes: toIso(get("closes")),
      freezeFrom: toIso(get("busy from")), freezeTo: toIso(get("busy to")), connectBy: toIso(get("connect by")), done: [...new Set(done)], failsFirst: [],
    };
    const wrong = firmProblems(f);
    const odd = done.filter((d) => !known.includes(d));
    if (odd.length) wrong.push(`done has "${odd[0].slice(0, 30)}", which is none of ${known.join(", ")}`);
    if (seen.has(f.name.toLowerCase())) wrong.push("the name is in the list twice");
    seen.add(f.name.toLowerCase());
    if (wrong.length) problems.push(`Line ${line}, ${f.name || "no name"}: ${wrong.join("; ")}.`);
    return f;
  });
  if (!firms.length) problems.push("The list has no firm.");
  return { firms, problems };
}
