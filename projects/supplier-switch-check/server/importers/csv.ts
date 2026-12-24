import { cents, writtenDate, type Json } from "./fields.js";
import { NotRecognised, type Draft, type DraftRow, type Entry } from "./types.js";

export const COLUMNS = ["person", "account", "account_type", "date", "amount", "direction", "description", "status"];

/** Quoted fields may hold commas, line breaks and doubled quotes. */
export function parseCsv(text: string): string[][] {
  const lines: string[][] = [];
  let [line, field, quoted]: [string[], string, boolean] = [[], "", false];
  for (let i = 0; i < text.length; i++) {
    const c = text[i]!;
    if (quoted) {
      if (c !== '"') field += c;
      else if (text[i + 1] === '"') { field += c; i++; } else quoted = false;
    } else if (c === '"' && field === "") quoted = true;
    else if (c === ",") { line.push(field); field = ""; }
    else if (c === "\n") { line.push(field); lines.push(line); [line, field] = [[], ""]; }
    else if (c !== "\r") field += c;
  }
  if (field !== "" || line.length) { line.push(field); lines.push(line); }
  return lines.filter((l) => l.some((f) => f.trim() !== ""));
}

export function splitCsv(text: string): Entry[] {
  const [head, ...rows] = parseCsv(text.replace(/^\uFEFF/, ""));
  const names = head?.map((h) => h.trim().toLowerCase()) ?? [];
  if (!COLUMNS.every((c) => names.includes(c))) throw new NotRecognised(`${names.length > 1 ? "A CSV file needs" : "The file is neither JSON nor a CSV with"} the columns ${COLUMNS.join(", ")}`);
  const records = rows.map((r) => Object.fromEntries(names.map((n, i) => [n, (r[i] ?? "").trim()])));
  return [...Map.groupBy(records, (r) => r.person || "person")].map(([person, transactions]) => ({
    person, format: "csv", fetched_at: writtenDate(transactions.find((t) => t.status === "balance")?.date), payload: { transactions },
  }));
}

/** A row with the status "balance" is not a payment: it gives the account's balance on the day of the fetch. */
export function readCsv(payload: Json): Draft {
  const rows = payload.transactions as Record<string, string>[];
  const accounts: Draft["accounts"] = [...Map.groupBy(rows, (r) => r.account || "account")].map(([id, mine]) => {
    const type = (mine[0]?.account_type ?? "").toLowerCase();
    const balance = mine.find((r) => r.status?.toLowerCase() === "balance");
    return { id, kind: /card|credit/.test(type) ? "card" as const : "deposit" as const, name: type || id, mask: null, balance_cents: cents(balance?.amount) };
  });
  return { accounts, problems: [], rows: rows.map(row) };
}

function row(r: Record<string, string>, ref: number): DraftRow {
  const bad = (reason: string): DraftRow => ({ ref, ok: false, outcome: "not_understood", reason });
  const status = (r.status ?? "").toLowerCase();
  if (status === "balance") return { ref, ok: false, outcome: "dropped", reason: "balance row, not a payment" };
  if (status !== "posted" && status !== "pending") return bad("status must be posted, pending or balance");
  const [amount, date, direction] = [cents(r.amount), writtenDate(r.date), (r.direction ?? "").toLowerCase()];
  if (amount === null) return bad("amount is missing or not in whole cents");
  if (!date) return bad("date must be YYYY-MM-DD");
  if (direction !== "in" && direction !== "out") return bad("direction must be in or out");
  if (amount === 0) return { ref, ok: false, outcome: "dropped", reason: "amount is zero" };
  return {
    ref, ok: true, key: `row ${ref}`,
    record: { ref, account: r.account || "account", date, cents: Math.abs(amount), direction, text: r.description ?? "", status },
  };
}
