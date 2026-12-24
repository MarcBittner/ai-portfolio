import type { Other, Row } from "./types";
import { seconds } from "./time";

export class ReadError extends Error {
  constructor(readonly line: number, message: string) { super(message); }
}
export const COLUMNS = ["instance", "time", "record", "key", "parent", "key_sent", "amount", "status", "code", "message"];
const MAX_ROWS = 5000;

/** Splits CSV text. A quoted cell may hold commas, quotes and line breaks. */
export function cells(text: string): { line: number; cells: string[] }[] {
  const out: { line: number; cells: string[] }[] = [];
  let row: string[] = [], cell = "", quoted = false, line = 1, from = 1;
  const close = () => {
    row.push(cell.trim()); cell = "";
    if (row.some((c) => c)) out.push({ line: from, cells: row });
    row = [];
  };
  const s = text.replace(/^\ufeff/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') cell += c;
      else if (s[i + 1] === '"') { cell += c; i++; } else quoted = false;
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === ",") { row.push(cell.trim()); cell = ""; }
    else if (c === "\n") { close(); from = line; }
    else cell += c;
  }
  if (quoted) throw new ReadError(from, "A quoted cell is not closed.");
  close();
  return out;
}

export function readRows(text: string): Row[] {
  const [head, ...body] = cells(text);
  const names = head?.cells.map((c) => c.toLowerCase()) ?? [];
  const missing = COLUMNS.filter((c) => !names.includes(c));
  if (missing.length) throw new ReadError(1, `The first line must name the columns. Missing: ${missing.join(", ")}.`);
  if (!body.length) throw new ReadError(2, "There is no failed record under the column names.");
  if (body.length > MAX_ROWS) throw new ReadError(MAX_ROWS + 2, `At most ${MAX_ROWS.toLocaleString("en-US")} lines can be read.`);
  const kinds = new Map<string, string>();
  return body.map(({ line, cells: c }) => {
    const at = (name: string) => c[names.indexOf(name)] ?? "";
    for (const name of ["record", "key", "time"]) if (!at(name)) throw new ReadError(line, `${name} is empty.`);
    for (const name of COLUMNS.slice(0, 7)) if (at(name).length > 80) throw new ReadError(line, `${name} is longer than 80 characters.`);
    if (seconds(at("time")) === null) throw new ReadError(line, `time is "${at("time").slice(0, 20)}". Write it like 02:14:05.`);
    const kind = at("record").toLowerCase(), before = kinds.get(at("key")) ?? kind;
    if (before !== kind) throw new ReadError(line, `key ${at("key")} is used for ${before} and for ${kind}. Each record needs its own key, for example with a prefix.`);
    kinds.set(at("key"), kind);
    const sent = at("key_sent").toLowerCase();
    if (!["yes", "no"].includes(sent)) throw new ReadError(line, "key_sent must be yes or no: did the flow send the external ID?");
    const status = at("status") ? Number(at("status")) : 0, amount = at("amount") ? Number(at("amount")) : 0;
    if (!Number.isInteger(status) || status < 0 || status > 599) throw new ReadError(line, `status is "${at("status").slice(0, 20)}". It must be an HTTP status, or empty.`);
    if (!Number.isFinite(amount) || Math.abs(amount) > 1e10) throw new ReadError(line, `amount is "${at("amount").slice(0, 20)}". It must be a number.`);
    return { instance: at("instance"), time: at("time"), record: kind, key: at("key"), parent: at("parent"), keySent: sent === "yes",
      amount, status, code: at("code").toUpperCase(), message: at("message").slice(0, 400) };
  });
}

/** One line for each integration that shares the account: name, calls at once, seconds a call, from, to. */
export function readOthers(text: string): Other[] {
  const list = cells(text);
  if (list.length > 20) throw new ReadError(21, "At most 20 other integrations.");
  return list.map(({ line, cells: c }) => {
    const calls = Number(c[1]), each = Number(c[2]), from = seconds(c[3] ?? ""), to = seconds(c[4] ?? "");
    if (!c[0] || !Number.isInteger(calls) || calls < 1 || calls > 100 || !(each >= 0.5 && each <= 600) || from === null || to === null || to <= from) {
      throw new ReadError(line, "Write: name, calls at once (1 to 100), seconds a call (0.5 to 600), from, to. For example: Web store, 5, 3, 00:00, 24:00");
    }
    return { name: c[0].slice(0, 40), calls, seconds: each, from, to };
  });
}
