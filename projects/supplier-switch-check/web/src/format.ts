import type { About, Edit, Explanation, Value } from "./api";

/** 3206.67 to 3,206.67, on the digits: a number from the calculator is shown, never calculated with. */
export function digits(value: string): string {
  const [whole, rest] = value.replace("-", "").split(".");
  return `${value.startsWith("-") ? "-" : ""}${whole!.replace(/\B(?=(\d{3})+$)/g, ",")}${rest ? `.${rest}` : ""}`;
}
export const show = (v: Value): string => (v.kind === "number" ? digits(v.value) : v.reason);
export const dollars = (cents: number): string => digits((cents / 100).toFixed(2));

const hundredths = (value: string) => Math.round(Number(value) * 100);
export function change(a: Value, b: Value): string {
  if (a.kind === "none" || b.kind === "none") return a.kind === b.kind ? "" : "no number";
  const d = hundredths(b.value) - hundredths(a.value);
  return d === 0 ? "" : signed((d / 100).toFixed(a.value.includes(".") ? 2 : 0));
}
export const signed = (value: string): string => (value.startsWith("-") ? digits(value) : `+${digits(value)}`);

export const ANSWER: Record<string, string> = { yes: "yes", no: "no", none: "no answer" };
export const USE: Record<string, string> = {
  income: "income", spending: "spending", fee: "overdraft fee", refund: "refund", transfer: "own transfer", transfer_not_proven: "own transfer, not proven",
};
export const RULES: { id: "direction" | "join_pending" | "own_transfers"; name: string }[] = [
  { id: "direction", name: "Read money direction from evidence" },
  { id: "join_pending", name: "Join pending and posted" },
  { id: "own_transfers", name: "Do not count own transfers as income" },
];
export const REASON: Record<string, string> = {
  average_income: "income below the limit", days_below_zero: "too many days below zero",
  "no number: average_income": "no number for income", "no number: days_below_zero": "no number for days below zero",
};

export function labelOf(about: About, choice: { base: string; edit: Edit | null }, name: string): string {
  const a = about.definitions[choice.base]!.attributes[name]!;
  return choice.edit && a.window === "main" ? a.template.replace("{months}", String(choice.edit.months)) : a.label;
}

export interface Step { label: string; from: number; to: number; text: string; kind: "total" | "up" | "down" }
/** The steps of the bar from the old number to the new one. Each cause starts where the one before it ended. */
export function steps(a: string, b: string, how: Explanation, names: [string, string], cause: (id: string) => string): Step[] {
  let at = hundredths(a);
  return [
    { label: names[0], from: 0, to: at, text: digits(a), kind: "total" },
    ...how.shares.map((s): Step => {
      const from = at;
      at += hundredths(s.share);
      return { label: cause(s.cause), from, to: at, text: signed(s.share), kind: at < from ? "down" : "up" };
    }),
    { label: names[1], from: 0, to: hundredths(b), text: digits(b), kind: "total" },
  ];
}
