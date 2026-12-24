import type { Change, Finding, Review, Seg } from "./types";

const EPOCH = Date.UTC(2000, 0, 1);
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const STATES: Record<string, string> = {
  covered: "Covered", unproven: "No proof yet", unqualified: "No valid credential", open: "Open",
};

export const usd = (cents: number) =>
  (cents < 0 ? "-" : "") + "$" + (Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const hours = (m: number) => {
  const h = Math.floor(m / 60), r = m % 60;
  return h && r ? `${h} h ${r} min` : h ? `${h} h` : `${r} min`;
};

export const when = (m: number) => {
  const d = new Date(EPOCH + m * 60000);
  return `${DAYS[d.getUTCDay()]} ${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`;
};

export const longDate = (iso: string) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-US", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

export const place = (a: number, b: number, from: number, to: number) => {
  const x = Math.max(a, from), y = Math.min(b, to);
  return { left: `${(100 * (x - from)) / (to - from)}%`, width: `${(100 * Math.max(0, y - x)) / (to - from)}%` };
};

export function days(from: number, to: number) {
  const out: { at: number; label: string }[] = [];
  for (let m = from; m < to; m += 1440) {
    const d = new Date(EPOCH + m * 60000);
    out.push({ at: m, label: `${DAYS[d.getUTCDay()]} ${d.getUTCDate()}` });
  }
  return out;
}

const minute = (s: string) => Math.round((Date.parse(s.replace(" ", "T") + ":00Z") - EPOCH) / 60000);

export function findingAt(findings: Finding[], post: string, [a, b, state]: Seg): Finding | undefined {
  const fits: Record<string, string[]> = { unproven: ["unproven"], unqualified: ["unqualified"] };
  const near = findings.filter((f) => f.post === post && f.windows.some(([x, y]) => minute(x) < b && minute(y) > a));
  return near.find((f) => (fits[state] ?? ["open_unbilled", "not_worked", "double_billed"]).includes(f.reason)) ?? near[0];
}

export function verdict(r: Review): string {
  const m = r.money;
  if (m.pay_now === m.billed) return `Pay the invoice in full: ${usd(m.billed)}.`;
  return `${m.disputed || m.credit ? "Short-pay" : "Part-pay"} this invoice: ${usd(m.pay_now)} of ${usd(m.billed)} now.`;
}

export function changeText(c: Change): string {
  const out = [c.pay_now ? `Pay now ${c.pay_now > 0 ? "rises" : "falls"} by ${usd(Math.abs(c.pay_now))}.` : "Pay now stays the same."];
  if (c.disputed > 0) out.push(`Disputed rises by ${usd(c.disputed)}.`);
  if (c.credit) out.push(`The service credit ${c.credit > 0 ? "grows" : "shrinks"} by ${usd(Math.abs(c.credit))}.`);
  if (c.fill[0] !== c.fill[1]) out.push(`Fill rate goes from ${c.fill[0].toFixed(2)}% to ${c.fill[1].toFixed(2)}%.`);
  if (c.step[0] !== c.step[1]) out.push(`Vendor step: ${c.step[0]} becomes ${c.step[1]}.`);
  return out.join(" ");
}

export const rowCount = (csv: string) => Math.max(0, csv.split("\n").filter((l) => l.trim()).length - 1);
