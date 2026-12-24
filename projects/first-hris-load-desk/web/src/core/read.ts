import { addDays, isIso, monthNumber } from "./dates";
import type { Data, Division, FileKey, PersonName, Problem, Rec, Texts } from "./types";

export const FILE_NAME: Record<FileKey, string> = {
  sheet: "HR sheet", payroll: "Payroll export", ledger: "Contractor ledger", logins: "Login directory", divisions: "Divisions",
};
export const MAX_ROWS = 2000;
export const MAX_CHARS = 1_000_000;

const COLUMNS: Record<FileKey, Record<string, { also: string[]; need?: boolean }>> = {
  sheet: {
    name: { also: ["name", "fullname", "employee", "employeename"], need: true }, "preferred name": { also: ["preferredname", "preferred", "knownas"] },
    division: { also: ["division", "department", "team"], need: true }, role: { also: ["role", "jobtitle", "title", "position"] },
    type: { also: ["type", "employmenttype", "contracttype", "basis"], need: true }, fte: { also: ["fte", "hours", "dayspwk"] },
    "start date": { also: ["startdate", "start", "commenced", "hiredate"], need: true }, "end date": { also: ["enddate", "end", "terminated", "lastday"] },
    "work email": { also: ["workemail", "email"] }, "personal email": { also: ["personalemail", "homeemail"] },
    salary: { also: ["salary", "salaryfulltime", "annualsalary", "basesalary", "pay"], need: true },
  },
  payroll: {
    "employee number": { also: ["empno", "employeeno", "employeenumber", "employeeid", "payrollno"], need: true },
    surname: { also: ["surname", "lastname", "familyname"], need: true }, "given names": { also: ["givennames", "givenname", "firstname", "firstnames"], need: true },
    email: { also: ["payslipemail", "email"] }, "cost centre": { also: ["costcentre", "costcenter", "division", "department"], need: true },
    basis: { also: ["basis", "type", "employmenttype"] }, commenced: { also: ["commenced", "startdate", "hiredate", "start"], need: true },
    terminated: { also: ["terminated", "enddate", "terminationdate", "end"], need: true },
    "annual pay": { also: ["annualpay", "annualsalary", "salary", "annual"], need: true }, fte: { also: ["fte"] },
  },
  ledger: {
    "supplier number": { also: ["supplierno", "suppliernumber", "supplierid", "vendorno"], need: true }, contact: { also: ["contact", "contactname", "name"], need: true },
    email: { also: ["email"] }, "cost centre": { also: ["costcentre", "costcenter", "division", "department"], need: true }, "day rate": { also: ["dayrate", "rate"] },
    "first invoice": { also: ["firstinvoice"] }, "last invoice": { also: ["lastinvoice", "lastinvoicedate"], need: true }, "po end": { also: ["poend", "purchaseorderend"] },
  },
  logins: {
    login: { also: ["login", "username", "account", "userid"], need: true }, "display name": { also: ["displayname", "name"], need: true }, email: { also: ["email", "mail"] },
    department: { also: ["department", "division"] }, "account type": { also: ["accounttype", "kind"] }, status: { also: ["status", "state"], need: true },
    "last sign-in": { also: ["lastsignin", "lastlogin", "lastlogon"] },
  },
  divisions: {
    code: { also: ["code", "costcentre", "costcenter"], need: true }, division: { also: ["division", "name"], need: true },
    "also written as": { also: ["alsowrittenas", "aliases"] }, minutes: { also: ["opspartnerminutes", "minutes", "partnerminutes"] },
  },
};

const LETTERS: Record<string, string> = { ø: "o", đ: "d", ł: "l", ß: "ss", æ: "ae", œ: "oe" };
export const plain = (s: string) =>
  s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/[øđłßæœ]/g, (c) => LETTERS[c]).replace(/['’.`]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim();

export function parseCsv(text: string): { line: number; cells: string[] }[] {
  const src = text.replace(/^\uFEFF/, "");
  const first = src.split(/\r?\n/, 1)[0];
  const sep = [",", ";", "\t"].map((c) => [c, first.split(c).length] as const).sort((a, b) => b[1] - a[1])[0][0];
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [], cell = "", quoted = false, line = 1, startLine = 1;
  const endRow = () => {
    cells.push(cell);
    if (cells.some((c) => c.trim())) rows.push({ line: startLine, cells: cells.map((c) => c.trim()) });
    cells = []; cell = "";
  };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c === '"' && src[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false;
      else cell += c;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === sep) { cells.push(cell); cell = ""; }
    else if (c === "\n") { endRow(); startLine = line; }
    else if (c !== "\r") cell += c;
  }
  if (cell || cells.length) endRow();
  return rows;
}

/** Day comes first, as in Australia. A date that only works month first is refused, not turned round. */
export function parseDate(raw: string): string | null {
  const s = raw.trim();
  let y: number, m: number, d: number, hit: RegExpMatchArray | null;
  if (/^\d{5}$/.test(s)) { const n = Number(s); return n >= 20000 && n <= 80000 ? addDays("1899-12-30", n) : null; }
  if ((hit = s.match(/^(\d{4})-(\d\d)-(\d\d)(?:[T ].*)?$/))) [y, m, d] = hit.slice(1).map(Number);
  else if ((hit = s.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d\d)$/))) [d, m, y] = hit.slice(1).map(Number);
  else if ((hit = s.match(/^(\d{1,2})[ -]([A-Za-z]{3,9})\.?[ -](\d{4}|\d\d)$/))) { d = Number(hit[1]); m = monthNumber(hit[2]); y = Number(hit[3]); }
  else return null;
  if (y < 100) y += 2000;
  const iso = `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  return isIso(iso) ? iso : null;
}
export function parseMoney(raw: string): number | null {
  const hit = raw.trim().replace(/^(AUD|A?\$)\s*/i, "").replace(/,(?=\d{3})/g, "").match(/^(\d+(?:\.\d+)?)\s*(k)?$/i);
  return hit ? Math.round(Number(hit[1]) * (hit[2] ? 1000 : 1) * 100) / 100 : null;
}
export function parseFte(raw: string): number | null {
  const hit = raw.trim().match(/^(\d+(?:\.\d+)?)\s*(%|days?)?$/i);
  if (!hit) return null;
  const n = Math.round((Number(hit[1]) / (hit[2] === "%" ? 100 : hit[2] ? 5 : 1)) * 1000) / 1000;
  return n > 0 && n <= 1 ? n : null;
}
function parseType(raw: string): string | null {
  const s = plain(raw);
  if (/contractor|freelance|abn/.test(s)) return "Contractor";
  if (/fix|temp|max/.test(s)) return "Fixed term";
  if (/casual/.test(s)) return "Casual";
  if (/perm|full time|part time|ongoing/.test(s)) return "Permanent";
  return null;
}
const tidy = (s: string) => (s === s.toUpperCase() && /\p{L}{2}/u.test(s) ? s.toLowerCase().replace(/(^|[\s'’-])(\p{L})/gu, (_, a, b) => a + b.toUpperCase()).replace(/^De /, "de ") : s);
function splitName(full: string): PersonName {
  if (full.includes(",")) { const [sur, given] = full.split(",").map((s) => s.trim()); return { given: tidy(given), surname: tidy(sur) }; }
  const [given, ...rest] = full.split(/\s+/);
  return { given: tidy(given), surname: tidy(rest.join(" ")) };
}

type Row = { line: number; get: (col: string) => string };
function table(file: FileKey, text: string, errors: string[]): Row[] {
  if (text.length > MAX_CHARS) { errors.push(`${FILE_NAME[file]}: larger than 1 million characters.`); return []; }
  const [head, ...body] = parseCsv(text);
  if (!head) { errors.push(`${FILE_NAME[file]}: the file is empty.`); return []; }
  const names = head.cells.map((c) => plain(c).replace(/ /g, ""));
  const at: Record<string, number> = {}, lost: string[] = [];
  for (const [col, { also, need }] of Object.entries(COLUMNS[file])) {
    at[col] = also.map((a) => names.indexOf(a)).find((i) => i >= 0) ?? -1;
    if (need && at[col] < 0) lost.push(col);
  }
  if (lost.length) { errors.push(`${FILE_NAME[file]}: no column for ${lost.join(", ")}. The first line must hold the column names.`); return []; }
  if (body.length > MAX_ROWS) { errors.push(`${FILE_NAME[file]}: ${body.length} rows, and this page takes ${MAX_ROWS}.`); return []; }
  const wide = body.find((r) => r.cells.length > head.cells.length);
  if (wide) { errors.push(`${FILE_NAME[file]}, line ${wide.line}: ${wide.cells.length} values for ${head.cells.length} columns. Put quotes round a value that holds a comma.`); return []; }
  return body.map((r) => ({ line: r.line, get: (col) => (at[col] >= 0 ? r.cells[at[col]] ?? "" : "") }));
}

export function readAll(texts: Texts): { data?: Data; errors: string[] } {
  const errors: string[] = [], problems: Problem[] = [];
  const rows = Object.fromEntries((Object.keys(COLUMNS) as FileKey[]).map((f) => [f, table(f, texts[f] ?? "", errors)])) as Record<FileKey, Row[]>;
  if (!errors.length && !rows.divisions.length) errors.push("Divisions: there are no rows.");

  const byWord = new Map<string, string>();
  const divisions: Division[] = [];
  for (const r of rows.divisions) {
    const id = r.get("division"), code = r.get("code");
    if (!id) { errors.push(`Divisions, line ${r.line}: no division name.`); continue; }
    const aliases = r.get("also written as").split(";").map((s) => s.trim()).filter(Boolean);
    for (const w of [id, code, `${code} ${id}`, ...aliases].map(plain).filter(Boolean)) {
      if (byWord.has(w) && byWord.get(w) !== id) errors.push(`Divisions, line ${r.line}: "${w}" already means ${byWord.get(w)}.`);
      byWord.set(w, id);
    }
    if (divisions.some((d) => d.id === id)) { errors.push(`Divisions, line ${r.line}: ${id} is listed twice.`); continue; }
    const minutes = r.get("minutes") ? Number(r.get("minutes")) : 60;
    if (!Number.isFinite(minutes) || minutes < 0) errors.push(`Divisions, line ${r.line}: minutes must be a number.`);
    divisions.push({ id, code, aliases, minutes });
  }

  const field = <T>(file: FileKey, r: Row, col: string, read: (s: string) => T | null): T | undefined => {
    const raw = r.get(col);
    if (!raw) return undefined;
    const v = read(raw);
    if (v === null) problems.push({ file, line: r.line, text: `cannot read ${col} "${raw}", so it is treated as empty` });
    return v ?? undefined;
  };
  const division = (s: string) => byWord.get(plain(s)) ?? byWord.get(plain(s).split(" ")[0]) ?? null;
  const emails = (...e: string[]) => [...new Set(e.map((s) => s.trim().toLowerCase()).filter((s) => s.includes("@")))];
  const recs: Rec[] = [];
  const used = new Map<string, number>();
  const add = (r: Rec) => {
    const before = used.get(r.id);
    if (before) errors.push(`${FILE_NAME[r.src]}: number ${r.no} is used twice, on lines ${before} and ${r.line}.`);
    used.set(r.id, r.line);
    recs.push(r);
  };
  const named = (file: FileKey, r: Row, ...parts: string[]) => {
    if (parts.every(Boolean)) return true;
    problems.push({ file, line: r.line, text: "has no name or number, so the row is left out" });
    return false;
  };

  const seen = new Map<string, number>(), sheetIds = new Map<string, number>();
  for (const r of rows.sheet) {
    if (!named("sheet", r, r.get("name"))) continue;
    const all = Object.keys(COLUMNS.sheet).map((c) => r.get(c)).join("|");
    if (seen.has(all)) { problems.push({ file: "sheet", line: r.line, text: `is an exact copy of line ${seen.get(all)}, so it is counted once` }); continue; }
    seen.set(all, r.line);
    // The sheet has no number of its own. A name with its email outlives a row being moved.
    const base = `sheet:${plain(r.get("name"))}:${(r.get("work email") || r.get("personal email")).toLowerCase()}`;
    const n = (sheetIds.get(base) ?? 0) + 1;
    sheetIds.set(base, n);
    add({
      id: n > 1 ? `${base}#${n}` : base, src: "sheet", line: r.line, no: `line ${r.line}`, name: { ...splitName(r.get("name")), preferred: r.get("preferred name") || undefined },
      emails: emails(r.get("work email"), r.get("personal email")), workEmail: r.get("work email").toLowerCase() || undefined, division: field("sheet", r, "division", division), role: r.get("role") || undefined,
      type: field("sheet", r, "type", parseType), start: field("sheet", r, "start date", parseDate), end: field("sheet", r, "end date", parseDate),
      annual: field("sheet", r, "salary", parseMoney), fte: field("sheet", r, "fte", parseFte),
    });
  }
  for (const r of rows.payroll) {
    if (!named("payroll", r, r.get("employee number"), r.get("surname"), r.get("given names"))) continue;
    add({
      id: `payroll:${r.get("employee number")}`, src: "payroll", line: r.line, no: r.get("employee number"), name: { given: tidy(r.get("given names")), surname: tidy(r.get("surname")) },
      emails: emails(r.get("email")), division: field("payroll", r, "cost centre", division), type: field("payroll", r, "basis", parseType), start: field("payroll", r, "commenced", parseDate),
      end: field("payroll", r, "terminated", parseDate), annual: field("payroll", r, "annual pay", parseMoney), fte: field("payroll", r, "fte", parseFte),
    });
  }
  for (const r of rows.ledger) {
    if (!named("ledger", r, r.get("supplier number"), r.get("contact"))) continue;
    add({
      id: `ledger:${r.get("supplier number")}`, src: "ledger", line: r.line, no: r.get("supplier number"), name: splitName(r.get("contact")), emails: emails(r.get("email")),
      division: field("ledger", r, "cost centre", division), type: "Contractor", start: field("ledger", r, "first invoice", parseDate), last: field("ledger", r, "last invoice", parseDate),
      end: field("ledger", r, "po end", parseDate), dayRate: field("ledger", r, "day rate", parseMoney),
    });
  }
  for (const r of rows.logins) {
    if (!named("logins", r, r.get("login"), r.get("display name"))) continue;
    add({
      id: `logins:${r.get("login").toLowerCase()}`, src: "logins", line: r.line, no: r.get("login"), name: splitName(r.get("display name")), emails: emails(r.get("email")),
      workEmail: r.get("email").toLowerCase() || undefined, division: field("logins", r, "department", division), last: field("logins", r, "last sign-in", parseDate),
      enabled: /^(enabled|active|yes|true)$/i.test(r.get("status")), shared: /shared|service|system/i.test(r.get("account type")),
    });
  }
  return errors.length ? { errors } : { data: { recs, divisions, problems }, errors };
}
