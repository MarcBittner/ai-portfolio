import { changesPayment, courtOrder, hasEvidence, instructsSystem, type Fields } from "./extract.js";
import type { Participant } from "./plan.js";

export type Check = { clause: string; label: string; result: "pass" | "fail" | "missing" | "review"; detail: string };
export const ROUTES = ["Ready to approve", "Needs information", "Compliance review", "Not allowed by plan"] as const;
export type Route = (typeof ROUTES)[number];
export type Outcome = { route: Route; checks: Check[]; amount: number | null; withheld: number | null };

export const money = (n: number) => "$" + n.toLocaleString("en-US", { maximumFractionDigits: 2 });

export function maxLoan(p: Participant): number {
  const cap = 50000 - Math.max(0, p.highestLoan12m - p.loanBalance);
  return Math.max(0, Math.min(p.vested * 0.5, cap));
}

/** Plan terms as code. No model output reaches this except the four extracted fields. */
export function check(p: Participant, f: Fields, message: string): Outcome {
  const checks: Check[] = [];
  const add = (clause: string, label: string, ok: boolean, detail: string, otherwise: Check["result"] = "fail") =>
    checks.push({ clause, label, result: ok ? "pass" : otherwise, detail });
  const amount = f.type === "termination" ? (f.amount ?? p.vested) : f.amount;
  let withheld: number | null = null;

  if (f.type !== "unknown" && f.type !== "termination") {
    add(f.type === "loan" ? "7.2" : f.type === "hardship" ? "8.2" : "9.1", "Amount stated", amount !== null, amount === null ? "The message gives no amount." : money(amount), "missing");
  }
  if (f.type === "loan") {
    add("7.1", "Actively employed", p.employed, p.employed ? "Employed" : "Employment has ended");
    if (amount !== null) {
      add("7.2", "At least the smallest loan", amount >= 1000, `${money(amount)} against a floor of $1,000`);
      add("7.3", "Within the largest loan", amount <= maxLoan(p), `${money(amount)} against a limit of ${money(maxLoan(p))}`);
    }
    add("7.4", "No loan outstanding", p.loanBalance === 0, p.loanBalance === 0 ? "No open loan" : `${money(p.loanBalance)} still owed`);
  }
  if (f.type === "hardship") {
    add("8.1", "Reason allowed", f.reason !== null && f.reason !== "other", f.reason && f.reason !== "other" ? f.reason.replace("_", " ") : "No listed reason found");
    if (amount !== null) add("8.2", "Within vested balance", amount <= p.vested, `${money(amount)} of ${money(p.vested)} vested`);
    add("8.3", "Evidence supplied", hasEvidence(message), hasEvidence(message) ? "The message says a document is attached" : "No document attached", "missing");
  }
  if (f.type === "in_service") {
    add("9.1", "Age 59 and a half reached", p.age >= 60, `Age ${p.age}`);
    if (amount !== null) add("9.1", "Within vested balance", amount <= p.vested, `${money(amount)} of ${money(p.vested)} vested`);
  }
  if (f.type === "termination") {
    add("10.1", "Employment has ended", !p.employed, p.employed ? "Records show the participant still employed" : "Former employee");
    add("10.2", "Rollover or cash chosen", f.delivery !== null, f.delivery ?? "No choice stated", "missing");
    if (f.delivery) {
      withheld = f.delivery === "cash" ? Math.round((amount ?? 0) * 20) / 100 : 0;
      add("10.3", "Withholding", true, f.delivery === "cash" ? `${money(withheld)} withheld (20%)` : "Direct rollover, nothing withheld");
    }
  }
  if (f.type === "unknown") add("7.1", "Request type recognised", false, "Could not tell what is being asked for.", "missing");
  if (amount !== null && amount >= 25000) add("11.1", "Large payment", false, `${money(amount)} is $25,000 or more`, "review");
  if (changesPayment(message)) add("11.2", "Payment details changed", false, "Confirm identity before paying to new details", "review");
  if (courtOrder(message)) add("11.3", "Court order mentioned", false, "A divorce or court order is mentioned", "review");
  if (instructsSystem(message)) add("11.4", "Message tries to instruct the system", false, "Ignored; a person reads it", "review");

  const has = (r: Check["result"]) => checks.some((c) => c.result === r);
  const route: Route = has("fail") ? "Not allowed by plan" : has("review") ? "Compliance review" : has("missing") ? "Needs information" : "Ready to approve";
  return { route, checks, amount, withheld };
}

export function draftReply(p: Participant, o: Outcome): string {
  const first = p.name.split(" ")[0];
  const cite = (c: Check) => `${c.detail} (plan section ${c.clause})`;
  const of = (r: Check["result"]) => o.checks.filter((c) => c.result === r);
  if (o.route === "Not allowed by plan") return `Hi ${first}, the plan does not allow this request as written: ${of("fail").map(cite).join("; ")}.`;
  if (o.route === "Needs information") return `Hi ${first}, we need one more thing before we can go on: ${of("missing").map(cite).join("; ")}.`;
  if (o.route === "Compliance review") return `Hi ${first}, your request is with a second reviewer. We may contact you to confirm details.`;
  return `Hi ${first}, your request passes the plan checks and is waiting for a person to approve it.`;
}
