import { usd } from "./plan";
import type { Detail } from "./workspace";

export const ACCOUNTS: Record<string, string> = {
  district: "District", wallet: "Wallet", held: "Set aside", spent: "Spent", program_cost: "Program pays", family_owes: "Family is billed",
};
const at = (t: string | Date) => new Date(t).toISOString().slice(0, 19).replace("T", " ");

/** A stopped case has a gap that nobody approved yet, so only the old gap may stand beside the word "approval". */
function approval({ case: c }: Detail): string {
  const choice = c.plan.choices.find((x) => x.id === c.cover);
  const reason = c.note ? ` Reason: ${c.note}` : "";
  if (c.status === "open") return "Nothing is approved yet.";
  if (c.status === "paused") return `Last approval: ${choice ? `${choice.label}, for` : "for"} a gap of ${usd(c.approved_shortfall ?? 0)}.${reason} The worker stopped, and the rest needs a new approval.`;
  return choice ? `Approved: ${choice.label}. Program ${usd(choice.program)}, family ${usd(choice.family)}.${reason}` : "Approved. There was no gap to cover.";
}

/** The file for the person who asks, months later, where the money went. */
export function auditText(d: Detail): string {
  const c = d.case, p = c.plan;
  return [
    `Settlement of ${c.id} (${c.program}), status: ${c.status}.`,
    `Term ${c.term_start} to ${c.term_end}. Left on ${c.left_on}. Notice came on ${c.notice_on}.`,
    `Released ${usd(c.released)}. Earned ${usd(p.earned)}: ${p.earnedWhy} Spent ${usd(p.spent)}. Gap ${usd(p.shortfall)}.`,
    approval(d),
    "", "ITEMS", ...p.lines.map((l) => `${l.bought_on}  ${usd(l.amount).padStart(11)}  ${l.what} (${l.kind}, ${l.state}). ${l.why}`),
    "", "LEDGER (UTC)", ...d.journals.map((j) => `${at(j.at)}  ${usd(j.amount).padStart(11)}  ${ACCOUNTS[j.from]} -> ${ACCOUNTS[j.to]}: ${j.memo}`),
    "", "BANK REQUESTS", ...d.bank.map((b) => `${b.key}  ${usd(b.amount)} to ${b.payee}, payment ${b.payment}${b.repeated ? ", asked again, not paid again" : ""}`),
    "", "HISTORY (UTC)", ...d.events.map((e) => `${at(e.at)}  ${e.who}: ${e.what}`),
    "", "CHECKS", ...d.checks.map((k) => `${k.ok ? "ok    " : "FAILED"}  ${k.name}`), "",
  ].join("\n");
}
