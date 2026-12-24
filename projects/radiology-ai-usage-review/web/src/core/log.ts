import { minutes, stamp } from "./dates";
import type { Study } from "./types";

export const COLUMNS = ["study_id", "acquired_at", "device", "study_description", "age", "referral_source", "ai_sent_at",
  "ai_result_at", "ai_status", "ai_flag", "result_opened_at", "report_signed_at", "reader"] as const;
type Column = (typeof COLUMNS)[number];

export interface Problem {
  line: number;
  why: string;
}
export interface ParsedLog {
  studies: Study[];
  problems: Problem[];
  refusal: string;
}

const PATIENT = /nhs|patient|surname|forename|first_?name|last_?name|full_?name|\bdob\b|birth|postcode|address|\bmrn\b|hospital_?n/i;

/** The check digit of an NHS number: weights 10 down to 2, modulo 11. */
export function isNhsNumber(text: string): boolean {
  const d = text.replace(/[\s-]/g, "");
  if (!/^\d{10}$/.test(d)) return false;
  let sum = 0;
  for (let i = 0; i < 9; i++) sum += Number(d[i]) * (10 - i);
  return (11 - (sum % 11)) % 11 === Number(d[9]);
}

function* rows(text: string, sep: string): Generator<{ line: number; cells: string[] }> {
  let cells: string[] = [], cell = "", quoted = false, line = 1, start = 1;
  const src = text.endsWith("\n") ? text : text + "\n";
  for (let i = 0; i < src.length; i++) {
    const ch = src[i];
    if (quoted) {
      if (ch === '"' && src[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') quoted = false;
      else { if (ch === "\n") line++; cell += ch; }
    } else if (ch === '"' && cell === "") quoted = true;
    else if (ch === sep) { cells.push(cell.trim()); cell = ""; }
    else if (ch === "\n") {
      cells.push(cell.trim());
      if (cells.some(Boolean)) yield { line: start, cells };
      cells = []; cell = ""; start = ++line;
    } else if (ch !== "\r") cell += ch;
  }
  if (quoted) yield { line: start, cells: ["a quote that never closes"] };
}

export function parseLog(text: string): ParsedLog {
  const refuse = (refusal: string): ParsedLog => ({ studies: [], problems: [], refusal });
  const src = text.replace(/^\uFEFF/, "");
  const first = src.split("\n", 1)[0];
  const sep = [",", ";", "\t"].reduce((a, b) => (first.split(b).length > first.split(a).length ? b : a));
  const all = [...rows(src, sep)];
  if (!all.length) return refuse("The file is empty.");
  const head = all[0].cells.map((c) => c.toLowerCase());
  const personal = head.find((c) => PATIENT.test(c));
  if (personal) return refuse(`Column "${personal}" looks like it identifies patients. Remove it at the trust and export again.`);
  const missing = COLUMNS.filter((c) => !head.includes(c));
  if (missing.length) return refuse(`Missing column${missing.length > 1 ? "s" : ""}: ${missing.join(", ")}.`);
  const body = all.slice(1);
  for (let c = 0; c < head.length; c++) {
    const filled = body.map((r) => r.cells[c]).filter(Boolean);
    // One random ten-digit number in eleven has a valid check digit, so a column of them must be mostly valid to count.
    if (filled.length && filled.filter(isNhsNumber).length * 2 >= filled.length)
      return refuse(`Column "${head[c]}" holds NHS numbers. Remove them at the trust and export again.`);
  }

  const studies: Study[] = [], problems: Problem[] = [], seen = new Set<string>();
  const at = Object.fromEntries(COLUMNS.map((c) => [c, head.indexOf(c)])) as Record<Column, number>;
  for (const { line, cells } of body) {
    const read = cells.length === head.length ? readRow((c) => cells[at[c]]) : `${cells.length} values, expected ${head.length}`;
    if (typeof read === "string") problems.push({ line, why: read });
    else if (seen.has(read.id)) problems.push({ line, why: `study ${read.id} appears twice; the first one counts` });
    else { seen.add(read.id); studies.push(read); }
  }
  return { studies, problems, refusal: studies.length ? "" : "No usable rows." + (problems[0] ? ` Line ${problems[0].line}: ${problems[0].why}.` : "") };
}

function readRow(get: (c: Column) => string): Study | string {
  for (const c of ["study_id", "device", "study_description", "referral_source"] as const) if (!get(c)) return `${c} is empty`;
  const time: Record<string, number | null> = {};
  for (const c of ["acquired_at", "ai_sent_at", "ai_result_at", "result_opened_at", "report_signed_at"] as const) {
    time[c] = get(c) ? minutes(get(c)) : null;
    if (time[c] === null && (get(c) || c === "acquired_at")) return `${c} is not a date and time`;
  }
  const age = Number(get("age"));
  if (!/^\d{1,3}$/.test(get("age")) || age > 120) return "age is not a whole number of years";
  const flag = get("ai_flag").toUpperCase();
  if (!["", "NONE", "URGENT"].includes(flag)) return `ai_flag must be URGENT, NONE or empty, not ${get("ai_flag")}`;
  const { acquired_at: acquired, ai_sent_at: sent, ai_result_at: result, result_opened_at: opened, report_signed_at: signed } = time;
  if (sent !== null && sent < acquired!) return "sent to the AI before it was acquired";
  if (result !== null && (sent === null || result < sent)) return "AI result without an earlier send time";
  if (opened !== null && (result === null || opened < result)) return "opened before the AI result existed";
  if (signed !== null && signed < acquired!) return "report signed before the X-ray was acquired";
  if (signed !== null && !get("reader")) return "report signed but no reader";
  const status = get("ai_status");
  if (result !== null && status && status.toUpperCase() !== "OK") return `has a result time but status ${status}`;
  return {
    id: get("study_id"), acquired: acquired!, device: get("device"), description: get("study_description"), age,
    source: get("referral_source"), sent, result, status: result !== null ? "OK" : status, urgent: flag === "URGENT",
    opened, signed, reader: get("reader"),
  };
}

const quote = (v: string) => (/[",\n]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v);
export function toCsv(studies: Study[]): string {
  const t = (m: number | null) => (m === null ? "" : stamp(m));
  const lines = studies.map((s) => [s.id, stamp(s.acquired), s.device, s.description, String(s.age), s.source, t(s.sent),
    t(s.result), s.status, s.urgent ? "URGENT" : "", t(s.opened), t(s.signed), s.reader].map(quote).join(","));
  return [COLUMNS.join(","), ...lines].join("\n") + "\n";
}
