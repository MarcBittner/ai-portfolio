import type { Call, Outcome, Reading } from "./types";

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const day = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });

export const RESULT: Record<Outcome, string> = {
  ask: "Not decided yet", authorize: "Authorize", deny: "Deny", refer: "Send to an adjudicator",
  duplicate: "Already authorized",
};

export interface Step { path: "read" | "ask" | "finish" | "recover"; label: string }

export function nextStep(call: Call): Step | null {
  if (call.status === "unknown") return { path: "recover", label: "Look it up, then finish" };
  if (call.status !== "open") return null;
  if (!call.decision) return { path: "read", label: "Read the call" };
  const labels: Record<Outcome, Step> = {
    ask: { path: "ask", label: "Ask the shop" },
    authorize: { path: "finish", label: `Authorize ${money(call.decision.total)}` },
    deny: { path: "finish", label: "Record the denial" },
    refer: { path: "finish", label: "Send to an adjudicator" },
    duplicate: { path: "finish", label: "Give the existing number" },
  };
  return labels[call.decision.outcome];
}

/** The next call where a shop still waits, looking forward from this one and then from the start. */
export function nextCall(calls: Call[], id: string): Call | undefined {
  const at = calls.findIndex((c) => c.id === id);
  return [...calls.slice(at + 1), ...calls.slice(0, at)].find((c) => c.status === "open" || c.status === "unknown");
}

const NAMES: [keyof Reading, string][] = [
  ["contract", "Contract"], ["vin8", "VIN, last eight"], ["repair_order", "Repair order"], ["odometer", "Odometer"],
  ["cause", "Cause"], ["labor_rate", "Labor rate"], ["work_started", "Work started"],
];

export function heardFields(r: Reading) {
  return NAMES.map(([key, label]) => {
    const v = r[key];
    let value = v === null ? null : String(v);
    if (key === "odometer" && r.odometer !== null) value = `${r.odometer.toLocaleString("en-US")} miles`;
    if (key === "labor_rate" && r.labor_rate !== null) value = `${money(r.labor_rate)} an hour`;
    if (key === "work_started" && v !== null) value = v ? "Yes" : "No";
    return { label, value, quote: r.quotes[key] };
  });
}

/** Splits a turn into pieces and marks the sentences a claim field was taken from. */
export function marked(text: string, quotes: string[]) {
  return text.split(/(?<=[.?!])\s+/).map((s) => ({ text: s, used: quotes.includes(s) }));
}
