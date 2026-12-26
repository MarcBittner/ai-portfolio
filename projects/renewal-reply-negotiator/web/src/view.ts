import type { Account, Offer, Reading, Status } from "./types";

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
export const pct = (bp: number) => `${bp / 100}%`;

/** The open account is kept in the address, so reload and back stay on it. */
export const fromHash = (hash: string) => Number(/^#account-(\d+)$/.exec(hash)?.[1] ?? 1);

export const STATUS: Record<Status, string> = {
  waiting: "Waiting for a reply",
  drafted: "Draft ready",
  person: "Needs a person",
  agreed: "Agreed, not in billing",
  billing_unknown: "Billing in doubt",
  renewed: "Renewed",
};

export function terms(o: Offer): string {
  const price = o.discount_bp ? `${pct(o.discount_bp)} off` : o.rung === 0 ? "5% rise" : "same price as today";
  return `${o.seats} seats, ${price}, ${o.years} ${o.years === 1 ? "year" : "years"}${o.prepay ? ", paid up front" : ""}`;
}

export function wants(r: Reading): string {
  const parts = [
    r.discount_bp ? `${pct(r.discount_bp)} off` : r.price_objection ? "a lower price" : "",
    r.seats ? `${r.seats} seats` : "",
    r.person ?? "",
  ].filter(Boolean);
  return parts.join(", ") || "nothing the agent can act on";
}

export type Mark = "offered" | "draft" | "";
export function mark(a: Account, i: number): Mark {
  if (a.draft?.rung === i) return "draft";
  return a.on_table.rung === i ? "offered" : "";
}

/** The discount the customer wants and the open draft does not give, or null. */
export function overAsk(a: Account): number | null {
  const asked = a.reading?.discount_bp;
  return a.draft && asked && asked > a.draft.discount_bp ? asked : null;
}

export const tryLabel = (bp: number) => `Try to send it with ${pct(bp)} off`;

export const overpromise = (a: Account, bp: number) =>
  a.lang === "de" ? `Wir bestätigen auch die gewünschten ${bp / 100} % Rabatt.`
    : `We can also confirm the ${pct(bp)} discount you asked for.`;
