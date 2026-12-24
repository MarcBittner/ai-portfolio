import { cents, isObject, lastDigits, str, writtenDate, type Json } from "./fields.js";
import type { Account, Direction, Draft, DraftRow, Rules } from "./types.js";

/** Types that can only mean one direction. Nothing else is taken as evidence. */
const CERTAIN: Record<string, Direction> = {
  POSDEBIT: "out", ATMWITHDRAWAL: "out", FEE: "out", DIRECTDEPOSIT: "in", ATMDEPOSIT: "in",
};
const DEPOSIT = new Set(["CHECKING", "SAVINGS", "MONEYMARKET", "CD"]);
const CARD = new Set(["CREDITCARD", "CHARGECARD", "LINEOFCREDIT"]);

/** FDX wraps each entry in one key that names its kind, such as depositTransaction or locAccount. */
function unwrap(x: unknown, suffix: "Account" | "Transaction"): Json | null {
  if (!isObject(x)) return null;
  const key = Object.keys(x).find((k) => k.endsWith(suffix) && isObject(x[k]));
  return key ? (x[key] as Json) : x;
}

type Sign = { minusIs: Direction } | { unusable: string };

/**
 * The public page says in its text that a debit on a deposit account is positive, and shows a negative one in its example.
 * So neither is trusted: records whose type has only one possible direction decide, account by account.
 */
function signFromEvidence(name: string, rows: Json[]): Sign {
  const votes = { out: 0, in: 0 };
  for (const r of rows) {
    const [certain, amount] = [CERTAIN[str(r.transactionType) ?? ""], cents(r.amount)];
    if (certain && amount) votes[amount < 0 ? certain : certain === "out" ? "in" : "out"]++;
  }
  if (votes.out && votes.in) {
    const says = (n: number) => `${n} ${n === 1 ? "record says" : "records say"}`;
    return { unusable: `${name}: ${says(votes.out)} minus is money out, ${votes.in} ${votes.in === 1 ? "says" : "say"} plus is` };
  }
  if (!votes.out && !votes.in) return { unusable: `${name}: no record shows which sign means money out` };
  return { minusIs: votes.out ? "out" : "in" };
}

/** The first draft: minus is money out as in the example, and a card is "the other way round" as in the text. */
const signFromDocument = (liability: boolean): Sign => ({ minusIs: liability ? "in" : "out" });

export function readFdx(payload: Json, rules: Rules): Draft {
  const rows = (Array.isArray(payload.transactions) ? payload.transactions : []).map((t) => unwrap(t, "Transaction"));
  const listed = Array.isArray(payload.accounts) ? payload.accounts.map((a) => unwrap(a, "Account")).filter((a) => a !== null) : null;
  const problems: string[] = [];
  const byAccount = Map.groupBy(rows.filter((r) => r !== null), (r) => str(r.accountId) ?? "");
  const found = listed ?? [...byAccount.keys()].filter(Boolean).map((accountId): Json => ({ accountId, accountType: "CHECKING", nickname: "Account" }));
  if (!listed) problems.push("The file has no account list: every account is read as a deposit account without a balance");

  const signs = new Map<string, Sign>();
  const accounts: Draft["accounts"] = found.map((a) => {
    const type = (str(a.accountType) ?? "").toUpperCase();
    const liability = str(a.balanceType)?.toUpperCase() === "LIABILITY" || CARD.has(type);
    const account: Account = {
      id: str(a.accountId) ?? "", kind: liability ? "card" : "deposit", name: str(a.nickname) ?? str(a.productName) ?? type.toLowerCase(),
      mask: lastDigits(a.accountNumberDisplay), balance_cents: cents(a.currentBalance),
    };
    if (!DEPOSIT.has(type) && !CARD.has(type)) return { ...account, unusable: `account type ${type || "(none)"} is not read` };
    const mine = byAccount.get(account.id) ?? [];
    const sign = !rules.direction || !mine.length ? signFromDocument(liability) : signFromEvidence(account.name, mine);
    signs.set(account.id, sign);
    return "unusable" in sign ? { ...account, unusable: sign.unusable } : account;
  });
  return { accounts, problems, rows: rows.map((r, ref) => row(r, ref, signs)) };
}

function row(r: Json | null, ref: number, signs: Map<string, Sign>): DraftRow {
  const bad = (reason: string): DraftRow => ({ ref, ok: false, outcome: "not_understood", reason });
  if (!r) return bad("not a record");
  if (r.status === "AUTHORIZATION") return { ref, ok: false, outcome: "dropped", reason: "authorization: a hold, no money moved" };
  if (r.status !== "POSTED" && r.status !== "PENDING" && r.status !== "MEMO") return bad("unknown status");
  const amount = cents(r.amount);
  const date = writtenDate(r.postedTimestamp) ?? writtenDate(r.transactionTimestamp);
  const [id, account] = [str(r.transactionId), str(r.accountId)];
  if (amount === null) return bad("amount is missing or not in whole cents");
  if (!date) return bad("date is missing or not a timestamp");
  if (!id || !account) return bad("transactionId or accountId is missing");
  if (amount === 0) return { ref, ok: false, outcome: "dropped", reason: "amount is zero" };
  const sign = signs.get(account);
  const minusIs = sign && "minusIs" in sign ? sign.minusIs : "out";
  const direction = amount < 0 ? minusIs : minusIs === "out" ? "in" : "out";
  return {
    ref, ok: true, key: `${account}/${id}`,
    record: { ref, account, date, cents: Math.abs(amount), direction, text: str(r.description) ?? "", status: r.status === "POSTED" ? "posted" : "pending" },
  };
}
