export function money(cents: number): string {
  const sign = cents < 0 ? "-" : "";
  return sign + "$" + (Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export interface Delivery { received: number; posted: number; alreadySeen: number; changed: number; held: number }

export function describe(d: Delivery): string {
  return `${d.received} ${d.received === 1 ? "record" : "records"} received: ${d.posted} new ledger ${d.posted === 1 ? "entry" : "entries"}, ${d.alreadySeen} already seen, ${d.changed} changed.`;
}
