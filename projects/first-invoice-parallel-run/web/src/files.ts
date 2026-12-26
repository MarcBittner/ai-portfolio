import type { Contract, Tier, UsageEvent } from "./engine";
import fernwayContracts from "./samples/fernway-contracts.csv?raw";
import fernwayNovember from "./samples/fernway-november.csv?raw";
import fernwayOctober from "./samples/fernway-october.csv?raw";
import fernwayUsage from "./samples/fernway-usage.csv?raw";
import quillonContracts from "./samples/quillon-contracts.csv?raw";
import quillonNovember from "./samples/quillon-november.csv?raw";
import quillonOctober from "./samples/quillon-october.csv?raw";
import quillonUsage from "./samples/quillon-usage.csv?raw";

export interface Invoice { account: string; month: string; total: number }
export interface Book { contracts: Map<string, Contract>; events: Map<string, UsageEvent[]>; invoices: Invoice[]; notes: string[] }

export const SAMPLES = {
  fernway: { name: "Fernway Messaging", usage: fernwayUsage, contracts: fernwayContracts, october: fernwayOctober, november: fernwayNovember },
  quillon: { name: "Quillon Storage", usage: quillonUsage, contracts: quillonContracts, october: quillonOctober, november: quillonNovember },
};
export type SampleId = keyof typeof SAMPLES;

export const LIMITS = { events: 20_000, invoices: 400, bytes: 5_000_000 };
const SHOWN = 6;

function table(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') cell += c;
      else if (text[i + 1] === '"') { cell += c; i++; }
      else quoted = false;
    } else if (c === '"' && cell === "") quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) rows.push([...row, cell]);
  return rows;
}

// A comma only separates thousands: "427,66" is refused, not read as 42,766.
const money = (text: string) => {
  const m = /^\$?(-?)(\d{1,9}|\d{1,3}(?:,\d{3}){1,2})(?:\.(\d{1,2}))?$/.exec(text);
  return m ? (m[1] ? -1 : 1) * (Number(m[2].replaceAll(",", "")) * 100 + Number((m[3] ?? "").padEnd(2, "0"))) : undefined;
};
const moment = (text: string) => {
  const m = /^(\d{4}-\d{2}-\d{2})[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$/.exec(text);
  return m && day(m[1]) ? Date.parse(text.replace(" ", "T")) || undefined : undefined;
};
const day = (text: string) => {
  if (!/^20\d{2}-\d{2}-\d{2}$/.test(text)) return undefined;
  const at = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(+at) && at.toISOString().slice(0, 10) === text ? text : undefined;
};
const bands = (text: string): Tier[] | undefined => {
  const tiers: Tier[] = [];
  for (const part of text.split("|")) {
    const m = /^\s*(\*|\d{1,12}):(\d{1,6}(?:\.\d{1,6})?)\s*$/.exec(part);
    if (!m) return undefined;
    tiers.push({ upTo: m[1] === "*" ? null : Number(m[1]), price: Math.round(Number(m[2]) * 1_000_000) });
  }
  const tops = tiers.map((t) => t.upTo);
  const ordered = tops.every((t, i) => (i === tops.length - 1 ? t === null : t !== null && t > (tops[i - 1] ?? 0)));
  return ordered ? tiers : undefined;
};

class Reader {
  errors: string[] = [];
  read(file: string, text: string, columns: string[], each: (cell: Record<string, string>, bad: (why: string) => void) => void) {
    if (!text.trim()) return void this.errors.push(`${file}: the file is empty.`);
    const [head, ...rows] = table(text.replace(/^\uFEFF/, ""));
    const names = head.map((h) => h.trim().toLowerCase());
    const missing = columns.filter((c) => !names.includes(c));
    if (missing.length) return void this.errors.push(`${file}: missing column ${missing.join(", ")}.`);
    rows.forEach((row, index) => {
      if (row.every((c) => !c.trim())) return;
      const bad = (why: string) => void this.errors.push(`${file} line ${index + 2}: ${why}`);
      if (row.length !== head.length) return bad(`${row.length} columns, the first line has ${head.length}.`);
      each(Object.fromEntries(names.map((n, i) => [n, row[i].trim()])), bad);
    });
  }
}

const short = (text: string) => (text.length > 40 ? `${text.slice(0, 40)}...` : text);

export function loadFiles(usage: string, contracts: string, invoices: string): { book?: Book; errors: string[] } {
  const reader = new Reader();
  const book: Book = { contracts: new Map(), events: new Map(), invoices: [], notes: [] };

  reader.read("Contracts", contracts, ["account", "start_date", "platform_fee", "discount_pct", "minimum", "tiers"], (c, bad) => {
    const fee = money(c.platform_fee), minimum = money(c.minimum), tiers = bands(c.tiers);
    const discount = /^\d{1,3}(\.\d{1,2})?$/.test(c.discount_pct) ? Math.round(Number(c.discount_pct) * 100) : -1;
    if (!c.account) return bad("account is empty.");
    if (book.contracts.has(c.account)) return bad(`${short(c.account)} is listed already.`);
    if (!day(c.start_date)) return bad(`start_date "${short(c.start_date)}" is not a date like 2026-11-09.`);
    if (fee === undefined || fee < 0) return bad(`platform_fee "${short(c.platform_fee)}" is not an amount like 1250.00.`);
    if (minimum === undefined || minimum < 0) return bad(`minimum "${short(c.minimum)}" is not an amount like 1250.00.`);
    if (discount < 0 || discount > 10_000) return bad(`discount_pct "${short(c.discount_pct)}" is not between 0 and 100.`);
    if (!tiers) return bad(`tiers "${short(c.tiers)}" must look like 50000:1.20|200000:0.95|*:0.80, with rising limits and * last.`);
    book.contracts.set(c.account, { account: c.account, start: c.start_date, fee, discount, minimum, tiers });
  });

  let strangers = 0, count = 0;
  reader.read("Usage", usage, ["event_id", "account", "used_at", "received_at", "units"], (c, bad) => {
    const used = moment(c.used_at), received = moment(c.received_at);
    if (!c.event_id) return bad("event_id is empty.");
    if (used === undefined) return bad(`used_at "${short(c.used_at)}" needs a date, a time and a time zone, like 2026-11-30T23:10:00Z.`);
    if (received === undefined) return bad(`received_at "${short(c.received_at)}" needs a date, a time and a time zone, like 2026-11-30T23:10:00Z.`);
    if (!/^\d{1,9}$/.test(c.units)) return bad(`units "${short(c.units)}" is not a whole number under a billion.`);
    count++;
    if (!book.contracts.has(c.account)) return void strangers++;
    const list = book.events.get(c.account) ?? [];
    list.push({ id: c.event_id, account: c.account, used, received, units: Number(c.units) });
    book.events.set(c.account, list);
  });

  const seen = new Set<string>();
  reader.read("Old invoices", invoices, ["account", "month", "total"], (c, bad) => {
    const total = money(c.total), contract = book.contracts.get(c.account);
    if (!/^20\d{2}-(0[1-9]|1[0-2])$/.test(c.month)) return bad(`month "${short(c.month)}" must look like 2026-11.`);
    if (total === undefined) return bad(`total "${short(c.total)}" is not an amount like 1250.00.`);
    if (!contract) return bad(`no contract for "${short(c.account)}".`);
    if (contract.start.slice(0, 7) > c.month) return bad(`the contract of ${short(c.account)} starts ${contract.start}, after this invoice.`);
    if (seen.has(`${c.month} ${c.account}`)) return bad(`${short(c.account)} already has an invoice for ${c.month}.`);
    seen.add(`${c.month} ${c.account}`);
    book.invoices.push({ account: c.account, month: c.month, total });
  });

  const { errors } = reader;
  if (count > LIMITS.events) errors.push(`Usage: ${count} events, the page takes up to ${LIMITS.events}.`);
  if (book.invoices.length > LIMITS.invoices) errors.push(`Old invoices: ${book.invoices.length} rows, the page takes up to ${LIMITS.invoices}.`);
  if (!errors.length && !book.invoices.length) errors.push("Old invoices: no invoice to compare with.");
  if (errors.length) return { errors: errors.length > SHOWN ? [...errors.slice(0, SHOWN), `and ${errors.length - SHOWN} more.`] : errors };

  if (strangers) book.notes.push(strangers === 1 ? "1 usage event belongs to an account with no contract. It is not billed here." : `${strangers} usage events belong to accounts with no contract. They are not billed here.`);
  const months = [...new Set(book.invoices.map((i) => i.month))];
  for (const month of months) {
    const unbilled = [...book.contracts.values()].filter((c) => c.start.slice(0, 7) <= month && !seen.has(`${month} ${c.account}`));
    if (unbilled.length) book.notes.push(`${unbilled.length === 1 ? "1 account with a contract has" : `${unbilled.length} accounts with a contract have`} no old invoice for ${month}: ${unbilled.slice(0, 3).map((c) => short(c.account)).join(", ")}${unbilled.length > 3 ? " and more" : ""}.`);
  }
  book.invoices.sort((a, b) => a.account.localeCompare(b.account) || a.month.localeCompare(b.month));
  return { book, errors: [] };
}
