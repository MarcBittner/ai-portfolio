export type FileName = "people" | "accounts" | "reviews" | "tickets" | "agents" | "log" | "register";
export type Texts = Record<FileName, string>;
export type Row = { line: number; v: Record<string, string>; t: Record<string, number | null>; list: Record<string, string[]> };
export type Records = Record<FileName, Row[]>;
export type Problem = { file: FileName; line: number; text: string };

type Kind = "text" | "need" | "time" | "needTime" | "endTime" | "yesno" | "list" | "minutes" | readonly string[];

export const FILES: Record<FileName, { title: string; from: string; columns: Record<string, Kind> }> = {
  people: { title: "People", from: "HR system", columns: {
    person_id: "need", name: "need", emails: "list", team: "text", joined_at: "needTime", left_at: "endTime" } },
  accounts: { title: "Accounts", from: "Every system, including those outside single sign-on", columns: {
    system: "need", account: "need", owner_email: "text", privileged: "yesno", client_data: "yesno",
    status: ["active", "disabled"], granted_at: "needTime", last_used_at: "time", disabled_at: "time" } },
  reviews: { title: "Access reviews", from: "Review sign-offs", columns: {
    reviewed_at: "needTime", system: "need", account: "need", reviewer_email: "need", decision: ["keep", "remove"] } },
  tickets: { title: "Tickets", from: "IT service desk", columns: {
    ticket: "need", subject: "need", about: "text", closed_at: "time" } },
  agents: { title: "AI agents", from: "AI system inventory", columns: {
    agent: "need", owner_email: "text", approved_tools: "list", client_data: "yesno", changed_at: "needTime",
    impact_assessed_at: "time", status: ["on", "off"], stop_limit_minutes: "minutes" } },
  log: { title: "Agent log", from: "Agent gateway", columns: {
    at: "needTime", agent: "need", event: ["action", "stop", "start"], tool: "text", client_data: "yesno" } },
  register: { title: "Control register", from: "What the paperwork says today", columns: {
    control: ["C1", "C2", "C3", "C4", "C5", "C6"], status: ["effective", "not effective"], evidence: "text" } },
};
export const FILE_NAMES = Object.keys(FILES) as FileName[];
export const MAX_ROWS = 20000;
const DAY = 86400000;

/** Times without a zone are read as UTC. A bare leaving date means the end of that day, so a last working day is not a breach. */
export function parseTime(raw: string, endOfDay = false): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?)?$/.exec(raw.trim());
  if (!m) return null;
  const [y, mo, d, h, mi, s] = [m[1], m[2], m[3], m[4] ?? "0", m[5] ?? "0", m[6] ?? "0"].map(Number);
  const utc = Date.UTC(y, mo - 1, d, h, mi, s);
  const back = new Date(utc);
  if (back.getUTCMonth() !== mo - 1 || back.getUTCDate() !== d || h > 23 || mi > 59 || s > 59) return null;
  if (!m[4]) return endOfDay ? utc + DAY - 60000 : utc;
  if (!m[7] || m[7] === "Z") return utc;
  const [oh, om] = m[7].slice(1).split(":").map(Number);
  return utc - (m[7][0] === "-" ? -1 : 1) * (oh * 60 + om) * 60000;
}

export function splitCsv(text: string): { line: number; cells: string[] }[] {
  const src = text.replace(/^\uFEFF/, "");
  const head = src.split(/\r?\n/, 1)[0];
  const sep = !head.includes(",") && head.includes(";") ? ";" : !head.includes(",") && head.includes("\t") ? "\t" : ",";
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ line: start, cells: cells.map((c) => c.trim()) });
    cells = [];
    cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (ch === "\n") line++;
    if (quoted) {
      if (ch === '"' && src[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (ch === sep) { cells.push(cell); cell = ""; }
    else if (ch === "\n") { endRow(); start = line; }
    else if (ch !== "\r") cell += ch;
  }
  if (quoted) throw new Error(`A quote opened on line ${start} is never closed`);
  endRow();
  return rows;
}

function readFile(file: FileName, text: string, asOf: number, out: Problem[]): Row[] {
  const { columns, title } = FILES[file];
  const bad = (line: number, t: string) => { out.push({ file, line, text: t }); };
  let raw;
  try { raw = splitCsv(text); } catch (e) { bad(1, (e as Error).message); return []; }
  if (!raw.length) { bad(1, `${title} is empty. The first line must name the columns.`); return []; }
  if (raw.length > MAX_ROWS) { bad(1, `${title} has more than ${MAX_ROWS} rows. Export a shorter period.`); return []; }
  const head = raw[0].cells.map((c) => c.toLowerCase());
  const missing = Object.keys(columns).filter((c) => !head.includes(c));
  if (missing.length) { bad(1, `Missing column${missing.length > 1 ? "s" : ""}: ${missing.join(", ")}`); return []; }
  return raw.slice(1).map(({ line, cells }) => {
    const row: Row = { line, v: {}, t: {}, list: {} };
    if (cells.length !== head.length) bad(line, `${cells.length} values, but the first line names ${head.length} columns`);
    for (const [name, kind] of Object.entries(columns)) {
      const value = cells[head.indexOf(name)] ?? "";
      row.v[name] = value;
      if (Array.isArray(kind) || kind === "yesno") {
        const allowed = Array.isArray(kind) ? (kind as readonly string[]) : ["yes", "no"];
        const hit = allowed.find((a) => a.toLowerCase() === value.toLowerCase());
        if (hit) row.v[name] = hit; else bad(line, `${name} is "${value}". Use ${allowed.join(" or ")}.`);
      } else if (kind === "need") {
        if (!value) bad(line, `${name} is empty`);
      } else if (kind === "list") {
        row.list[name] = value.split("|").map((x) => x.trim()).filter(Boolean);
      } else if (kind === "minutes") {
        if (!/^\d{1,4}$/.test(value)) bad(line, `${name} is "${value}". Use whole minutes.`);
      } else if (kind !== "text") {
        const t = value ? parseTime(value, kind === "endTime") : null;
        if (value && t === null) bad(line, `${name} is "${value}". Use a date like 2026-12-04T17:00Z.`);
        if (!value && kind === "needTime") bad(line, `${name} is empty`);
        if (t !== null && kind !== "endTime" && t > asOf) bad(line, `${name} is later than the export time`);
        row.t[name] = t;
      }
    }
    return row;
  });
}

function crossCheck(r: Records, out: Problem[]) {
  const once = (file: FileName, id: (x: Row) => string, what: string) => {
    const seen = new Map<string, number>();
    for (const x of r[file]) {
      const k = id(x).toLowerCase();
      if (seen.has(k)) out.push({ file, line: x.line, text: `${what} is already on line ${seen.get(k)}` });
      else seen.set(k, x.line);
    }
  };
  once("accounts", (x) => `${x.v.system}/${x.v.account}`, "This account");
  once("agents", (x) => x.v.agent, "This agent");
  once("register", (x) => x.v.control, "This control");
  for (const a of r.accounts) {
    if (a.v.status === "disabled" && a.t.disabled_at === null) out.push({ file: "accounts", line: a.line, text: "status is disabled but disabled_at is empty" });
    if (a.v.status === "active" && a.t.disabled_at !== null) out.push({ file: "accounts", line: a.line, text: "status is active but disabled_at has a date" });
  }
  for (const p of r.people) if (!p.list.emails?.length) out.push({ file: "people", line: p.line, text: "emails is empty" });
}

export function parseAll(texts: Texts, asOf: number): { records: Records; problems: Problem[] } {
  const problems: Problem[] = [];
  const records = Object.fromEntries(FILE_NAMES.map((f) => [f, readFile(f, texts[f], asOf, problems)])) as Records;
  if (!problems.length) crossCheck(records, problems);
  return { records, problems };
}
