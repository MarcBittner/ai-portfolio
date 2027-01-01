import type { Answer, Answers, FieldPlan, Plan } from "./types";

export const money = (n: number) => (n < 0 ? "-" : "") + "$" + Math.round(Math.abs(n)).toLocaleString("en-US");
/** "fleet size and who signs" */
export const list = (x: string[]) => x.map((w) => w.toLowerCase()).join(", ").replace(/, ([^,]*)$/, " and $1");
export const hours = (n: number) => Math.round(n).toLocaleString("en-US") + " h";
const one = (n: number) => String(Math.round(n * 10) / 10);

const PART: Record<string, string> = { hand: "by hand", rules: "rules", small: "small model", large: "large model", run: "added run" };
export function optionName(option: string): string {
  const text = option.split("+").map((p) => PART[p]).join(", then ");
  return text[0].toUpperCase() + text.slice(1);
}

export const MODE = { auto: "Writes itself", confirm: "Rep confirms", hand: "Rep types" } as const;

/** Why the field may or may not write without a rep. */
export function whyMode(f: FieldPlan, n: number): string {
  const o = f.options.find((x) => x.option === f.chosen)!;
  if (o.option === "hand") return "The tool leaves this field to the rep.";
  const seen = `${o.wrong} wrong in ${n} calls could still mean up to ${one(o.upper)} wrong in 100`;
  if (o.mode === "auto") return `${seen}. Your limit is ${one(f.limit)}.`;
  if (o.proven) return `${seen}, inside your limit of ${one(f.limit)}. But repairing those errors later costs more than a look now.`;
  return `${seen}, over your limit of ${one(f.limit)}. ` +
    (o.needed ? `It would take ${o.needed} labelled calls with no further error to clear it.` : "No test under 1,000 calls could clear it.");
}

/** The better option this field cannot have, and what stands in the way. */
export function whyNot(f: FieldPlan, budget: number): string {
  const better = f.options.filter((o) => o.swap.total < -1).sort((a, b) => a.swap.total - b.swap.total)[0];
  if (!better) return "";
  const gain = `${optionName(better.option)} would save ${money(-better.swap.total)} a month`;
  return better.swap.over_budget
    ? `${gain}, but lifts the model bill to ${money(Math.ceil(better.swap.new_bill))}. The budget is ${money(budget)}.`
    : `You fixed this choice. ${gain}.`;
}

/** The risk the table leaves out: errors the test did not show but cannot exclude. */
export function unseen(p: Pick<Plan, "unseen_wrong" | "unseen_upper" | "unseen_upper_cost">): string {
  const count = (n: number) => Math.round(n).toLocaleString("en-US");
  const seen = p.unseen_wrong >= 1 ? `The table counts about ${count(p.unseen_wrong)} wrong values a month written unseen, the rate seen in the test.`
    : "No wrong value turned up in the fields that write themselves, so the table counts none.";
  return `${seen} The true number could be up to ${count(p.unseen_upper)} a month, and repairing those would cost ${money(p.unseen_upper_cost)}. ` +
    "The plan was also picked on these same calls. Test it on fresh ones, then check a sample of written values each week.";
}

/** One line per field whose route or right to write changed between two plans. */
export function changes(before: Plan, after: Plan, names: Record<string, string>): string[] {
  const out: string[] = [];
  for (const [f, now] of Object.entries(after.fields)) {
    const was = before.fields[f];
    if (was.chosen !== now.chosen) {
      const reason = whyNot(now, after.budget);
      out.push(`${names[f]}: ${optionName(was.chosen).toLowerCase()} became ${optionName(now.chosen).toLowerCase()}. ${reason}`.trim());
    }
    if (was.mode !== now.mode) out.push(`${names[f]}: "${MODE[was.mode]}" became "${MODE[now.mode]}". ${whyMode(now, after.n)}`);
  }
  return out;
}

/** What an option answered on one call: the first part that found a value, as the plan counts it. */
export function answerOf(option: string, call: string, field: string, all: Record<string, Answers>): { by: string; answer: Answer | null } {
  let last: { by: string; answer: Answer | null } = { by: "", answer: null };
  for (const part of option.split("+")) {
    const answer = all[part]?.[call]?.[field] ?? null;
    last = { by: part, answer };
    if (answer && (answer.state === "R" || answer.state === "W")) return last;
  }
  return last;
}

/** Splits a call around the quoted words so the page can mark them. */
export function mark(text: string, quote: string): [string, string, string] {
  const at = quote ? text.toLowerCase().indexOf(quote.toLowerCase()) : -1;
  return at < 0 ? [text, "", ""] : [text.slice(0, at), text.slice(at, at + quote.length), text.slice(at + quote.length)];
}
