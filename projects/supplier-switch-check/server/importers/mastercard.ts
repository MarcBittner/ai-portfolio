import { cents, epochDate, isObject, lastDigits, str, type Json } from "./fields.js";
import type { Account, Draft, DraftRow } from "./types.js";

const DEPOSIT = new Set(["checking", "savings", "moneymarket", "cd", "unknown"]);
const CARD = new Set(["creditcard", "lineofcredit"]);

/** Transactions as documented for Mastercard Open Finance US: money out is negative, dates are epoch seconds. */
export function readMastercard(payload: Json): Draft {
  const listed = Array.isArray(payload.accounts) ? payload.accounts.filter(isObject) : null;
  const rows = Array.isArray(payload.transactions) ? payload.transactions : [];
  const problems: string[] = [];
  const accounts: Draft["accounts"] = (listed ?? []).map((a) => {
    const type = (str(a.type) ?? "unknown").toLowerCase();
    const known: Account = {
      id: str(a.id) ?? "", kind: CARD.has(type) ? "card" : "deposit", name: str(a.name) ?? type,
      mask: lastDigits(a.accountNumberDisplay ?? a.number), balance_cents: cents(a.balance),
    };
    return DEPOSIT.has(type) || CARD.has(type) ? known : { ...known, unusable: `account type ${type} is not read` };
  });
  if (!listed) {
    problems.push("The file has no account list: every account is read as a deposit account without a balance");
    for (const id of new Set(rows.filter(isObject).map((r) => str(r.accountId)).filter((x) => x !== null)))
      accounts.push({ id, kind: "deposit", name: "Account", mask: null, balance_cents: null });
  }
  return { accounts, problems, rows: rows.map((r, ref) => row(r, ref)) };
}

function row(r: unknown, ref: number): DraftRow {
  const bad = (reason: string): DraftRow => ({ ref, ok: false, outcome: "not_understood", reason });
  if (!isObject(r)) return bad("not a record");
  if (r.status === "shadow") return { ref, ok: false, outcome: "dropped", reason: "shadow: the bank no longer reports it" };
  if (r.status !== "active" && r.status !== "pending") return bad("unknown status");
  const amount = cents(r.amount);
  const date = epochDate(r.postedDate) ?? epochDate(r.transactionDate);
  const [id, account] = [str(r.id), str(r.accountId)];
  if (amount === null) return bad("amount is missing or not in whole cents");
  if (!date) return bad("date is missing or not epoch seconds");
  if (!id || !account) return bad("id or accountId is missing");
  if (amount === 0) return { ref, ok: false, outcome: "dropped", reason: "amount is zero" };
  return {
    ref, ok: true,
    // The documentation warns that an id is only unique together with its customer.
    key: `${str(r.customerId) ?? ""}/${account}/${id}`,
    record: { ref, account, date, cents: Math.abs(amount), direction: amount < 0 ? "out" : "in", text: str(r.description) ?? "",
      status: r.status === "pending" ? "pending" : "posted" },
  };
}
