import type { SchoolStatus, Student } from "./engine";

export const HEADER = ["school", "district", "group", "student", "school_status", "still_enrolled", "english_learner", "pretest", "minutes_named_version", "minutes_updated_version", "weekly_chatbot"];
export const MAX_ROWS = 50000;

function cells(text: string): string[][] {
  const out: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') cell += c;
      else if (text[i + 1] === '"') { cell += '"'; i++; }
      else quoted = false;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); out.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) { row.push(cell); out.push(row); }
  return out;
}

const YES = new Set(["yes", "y", "1", "true"]), NO = new Set(["no", "n", "0", "false"]);

/** Reads one row per student as assigned. Returns rows, or what is wrong and no rows. */
export function parseTrial(text: string): { rows: Student[]; errors: string[] } {
  const table = cells(text.replace(/^\ufeff/, ""));
  const errors: string[] = [];
  const fail = (m: string) => { if (errors.length < 5) errors.push(m); };
  const done = () => ({ rows: [], errors });
  if (!table.length) return fail("The file is empty."), done();
  const head = table[0].map((h) => h.trim().toLowerCase());
  const missing = HEADER.filter((h) => !head.includes(h));
  if (missing.length) return fail(`Missing columns: ${missing.join(", ")}. Download the sample file to see the layout.`), done();
  if (table.length - 1 > MAX_ROWS) return fail(`The file has ${table.length - 1} rows. The limit is ${MAX_ROWS}.`), done();

  const rows: Student[] = [];
  const seen = new Set<string>(), schools = new Map<string, { tool: boolean; district: string; status: string }>();
  table.slice(1).forEach((r, i) => {
    if (r.every((c) => !c.trim())) return;
    const at = `Line ${i + 2}`;
    const get = (h: string) => (r[head.indexOf(h)] ?? "").trim();
    const flag = (h: string) => {
      const v = get(h).toLowerCase();
      if (!YES.has(v) && !NO.has(v)) fail(`${at}: ${h} must be yes or no.`);
      return YES.has(v);
    };
    const number = (h: string, low: number) => {
      const raw = get(h), v = Number(raw);
      if (raw === "" || !Number.isFinite(v) || v < low) fail(`${at}: ${h} must be a number${low === 0 ? ", 0 or more" : ""}.`);
      return v;
    };
    const school = get("school"), district = get("district"), student = get("student"), group = get("group").toLowerCase(), status = get("school_status").toLowerCase();
    if (!school || !district || !student) fail(`${at}: school, district and student must be filled in.`);
    if (group !== "tool" && group !== "comparison") fail(`${at}: group must be tool or comparison.`);
    if (!["in", "left", "gone"].includes(status)) fail(`${at}: school_status must be in, left or gone.`);
    const key = `${school}\u0000${student}`;
    if (seen.has(key)) fail(`${at}: student ${student.slice(0, 40)} is listed twice in school ${school.slice(0, 40)}.`);
    seen.add(key);
    const known = schools.get(school);
    if (!known) schools.set(school, { tool: group === "tool", district, status });
    else {
      const before = errors.length;
      if (known.tool !== (group === "tool")) fail(`${at}: school ${school.slice(0, 40)} is in both groups.`);
      if (known.district !== district) fail(`${at}: school ${school.slice(0, 40)} is in two districts.`);
      if (known.status !== status) fail(`${at}: school ${school.slice(0, 40)} has more than one status.`);
      // One message a school is enough: the later lines follow the corrected one.
      if (errors.length > before) schools.set(school, { tool: group === "tool", district, status });
    }
    rows.push({
      school, district, tool: group === "tool", student, schoolStatus: status as SchoolStatus, enrolled: flag("still_enrolled"),
      learner: flag("english_learner"), pretest: number("pretest", -Infinity), minutesNamed: number("minutes_named_version", 0),
      minutesUpdated: number("minutes_updated_version", 0), chatbot: flag("weekly_chatbot"),
    });
  });
  const perGroup = [true, false].map((t) => [...schools.values()].filter((s) => s.tool === t && s.status === "in").length);
  if (!errors.length && Math.min(...perGroup) < 2) fail("The file needs at least 2 schools in each group that are still in the study.");
  return errors.length ? done() : { rows, errors };
}

/** A cell that a spreadsheet would read as a formula gets a leading quote mark. */
const safe = (v: string) => {
  const t = /^[=+@\t]|^-(?!\d)/.test(v) ? `'${v}` : v;
  return /[",\n]/.test(t) ? `"${t.replaceAll('"', '""')}"` : t;
};

export function toCsv(rows: Student[]): string {
  const yes = (b: boolean) => (b ? "yes" : "no");
  return [HEADER.join(","), ...rows.map((r) => [
    r.school, r.district, r.tool ? "tool" : "comparison", r.student, r.schoolStatus, yes(r.enrolled), yes(r.learner),
    String(r.pretest), String(r.minutesNamed), String(r.minutesUpdated), yes(r.chatbot),
  ].map(safe).join(","))].join("\n") + "\n";
}
