import type { Account, Status } from "./api";

export function money(cents: number): string {
  const text = (Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: cents % 100 ? 2 : 0, maximumFractionDigits: 2 });
  return `${cents < 0 ? "-" : ""}$${text}`;
}
export const signed = (cents: number) => (cents > 0 ? `+${money(cents)}` : money(cents));
export const month = (ym: string) => new Date(`${ym}-01T00:00:00Z`).toLocaleDateString("en-US", { month: "long", timeZone: "UTC" });
export const bare = (account: string) => account.replace(/^\d+\s+/, "");

export const STATUS: Record<Status, string> = {
  quiet: "Nothing to explain", todo: "No draft yet", refused: "Draft refused", error: "Error in the books",
  question: "Waiting for your answer", ready: "Ready to sign", signed: "Signed off", reopened: "Reopened",
};

export function headline(a: Account): string {
  const name = bare(a.account);
  const move = a.change === 0 ? `${name} did not change` : `${name} is ${a.change > 0 ? "up" : "down"} ${money(Math.abs(a.change))}`;
  switch (a.status) {
    case "quiet": return `${move}. Nothing to explain.`;
    case "todo": return a.why_needed === "netting" ? `${move}, but large movements cancel out.` : `${move}. No draft yet.`;
    case "refused": return `${move}. This explanation does not hold.`;
    case "error": return `${move}, and the books are wrong.`;
    case "question": return `${move}. The ledger cannot say why.`;
    case "ready": return `${move}. The explanation holds.`;
    case "signed": return `${move}. Signed off.`;
    case "reopened": return `${move}. The signature no longer holds.`;
  }
}

/** The memo holds only accounts that need words, and says plainly which ones are not finished. */
export function memo(accounts: Account[], prior: string, current: string): string {
  const out = [`Operating expenses, ${month(current)} against ${month(prior)}`];
  for (const a of accounts) {
    if (!a.why_needed && a.status === "quiet") continue;
    out.push("", `${a.account}: ${money(a.prior)} to ${money(a.current)}, ${signed(a.change)}. ${STATUS[a.status]}.`);
    if (!a.result?.ok) continue;
    for (const d of a.result.drivers) {
      const said = a.questions.find((q) => q.party === d.party)?.answer.trim();
      out.push(`  ${signed(d.change)}  ${d.text}${said ? ` Reason given by the reviewer: ${said}` : ""}`);
    }
    if (a.result.unexplained) out.push(`  ${signed(a.result.unexplained)}  Not explained, below the limit.`);
  }
  return out.join("\n");
}
