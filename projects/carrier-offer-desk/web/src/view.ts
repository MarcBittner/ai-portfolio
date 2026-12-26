import type { Kind, Part, PartKey, State } from "./types";

export const usd = (n: number) => (Math.round(n) < 0 ? "-" : "") + "$" + Math.abs(Math.round(n)).toLocaleString("en-US");
export const pct = (x: number) => (x > 0 && x < 0.01 ? "under 1%" : x < 1 && x > 0.99 ? "over 99%" : `${Math.round(x * 100)}%`);
export const clock = (m: number) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
export const toField = (m: number) => clock(m).padStart(5, "0");
export function fromField(s: string): number | null {
  const m = /^(\d{1,2}):(\d{2})/.exec(s);
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

export function reads(kind: Kind, amount: number | null): string {
  switch (kind) {
    case "yes": return "Takes the offer";
    case "ask": return `Wants ${amount === null ? "its own rate" : usd(amount)}`;
    case "too_low": return "Refuses: rate too low";
    case "no_truck": return "No truck for this load";
    case "unclear": return "Not clear";
    case "ignore": return "Set aside";
  }
}

/** The message in three pieces, the middle one being the words the reading rests on. */
export function mark(text: string, quote: string): [string, string, string] {
  const flat = (s: string) => s.toLowerCase().replaceAll("’", "'");
  const at = quote ? flat(text).indexOf(flat(quote)) : -1;
  return at < 0 ? [text, "", ""] : [text.slice(0, at), text.slice(at, at + quote.length), text.slice(at + quote.length)];
}

/** The sample call list only makes sense on the sample lane. */
export const isOwn = (now: State, sample: State) =>
  now.log !== sample.log || now.load.lane !== sample.load.lane || now.load.miles !== sample.load.miles;

export const PARTS: Record<PartKey, { name: string; by: string; without: string }> = {
  whole: { name: "The whole desk", by: "All of the parts", without: "Rate ladder: start 5% under the lane, add a step after each no, take an ask within one step" },
  rate_named: { name: "Reading the rate a carrier names", by: "Language model, or fixed rules", without: "A named rate is logged as a plain no" },
  reason: { name: "Reading why a carrier said no", by: "Language model, or fixed rules", without: "“No truck” is logged as “rate too low”" },
  day_check: { name: "Asking if today is an ordinary day", by: "Statistics", without: "The lane's history is always believed" },
};

export function conclusion(parts: Part[]): string {
  const list = (xs: string[]) => (xs.length > 2 ? `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}` : xs.join(" and "));
  const say = (v: string) => list(parts.filter((p) => p.key !== "whole" && p.verdict === v)
    .map((p) => `${PARTS[p.key].name.toLowerCase()} (${usd(p.blend.gain)} a load)`));
  const line = (v: string, lead: string) => (say(v) ? `${lead} ${say(v)}.` : "");
  return [line("Keep it", "Keep"), line("Drop it", "Drop"), line("No proof", "No proof yet for")].filter(Boolean).join(" ");
}

export const paysFrom = (n: number | null) =>
  n === null ? "At no share of broken days" : n === 0 ? "Even with no broken days" : `From ${n} broken ${n === 1 ? "day" : "days"} in 100`;
