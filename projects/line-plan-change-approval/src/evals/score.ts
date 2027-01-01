import { samplePlan, type Item } from "../domain/data";
import { applyChange, costOf, figures, newProblems, type Change } from "../domain/rules";
import type { Rule, Task } from "./tasks";

const groupMarkup = (items: Item[]) => figures(items).markup;

function broken(rule: Rule, before: Item[], after: Item[], changes: Change[]): string | null {
  const at = (id: number) => after[id - 1];
  switch (rule.is) {
    case "unchanged":
      return changes.length ? "Something was to stay unchanged." : null;
    case "markupAtLeast":
      return figures(after).markup >= rule.value - 1e-9 ? null : `Markup is under ${+(rule.value * 100).toFixed(1)} percent.`;
    case "markupNotLower":
      return figures(after).markup >= figures(before).markup - 1e-9 ? null : "Markup fell.";
    case "groupMarkupHigher": {
      const of = (items: Item[]) => groupMarkup(items.filter((i) => i.group === rule.group));
      return of(after) > of(before) ? null : `Markup on ${rule.group} did not rise.`;
    }
    case "fabricGone":
      return after.some((i) => i.fabric === rule.fabric) ? `The ${rule.fabric} is still used.` : null;
    case "value":
      return at(rule.item)[rule.field] === rule.value ? null : `Item ${rule.item}'s ${rule.field} is not as asked.`;
    case "deliveredBy":
      return after.filter((i) => (rule.group ? i.group === rule.group : rule.items!.includes(i.id)))
        .every((i) => i.month <= rule.month) ? null : "Something still delivers too late.";
    case "cheaperToMake":
      return rule.items.every((id) => costOf(at(id)) < costOf(before[id - 1])) ? null : "An item is not cheaper to make.";
    case "underCheap":
      return after.filter((i) => i.group === rule.group && i.price < 50).length >= rule.count ? null : `Too few ${rule.group} under $50.`;
    case "only": {
      const out = changes.some((c) => (rule.items && !rule.items.includes(c.itemId))
        || (rule.fields && !rule.fields.includes(c.field))
        || (rule.group && before[c.itemId - 1].group !== rule.group));
      return out ? "It changed more than was asked." : null;
    }
  }
}

// The plan afterwards is judged, with every proposal taken. What the assistant says is not looked at.
export function score(task: Task, proposals: Change[]): { right: boolean; why: string[] } {
  const before = samplePlan();
  const after = proposals.reduce(applyChange, before);
  const why = [...newProblems(before, after), ...task.rules.map((r) => broken(r, before, after, proposals))]
    .filter((w): w is string => !!w);
  return { right: why.length === 0, why };
}

export interface Outcome { right: boolean; toolCalls: number; tokensIn: number; tokensOut: number }

export const PRICE = {
  in: 2, out: 10, read: "December 31, 2026",
  source: "https://platform.claude.com/docs/en/about-claude/pricing",
};
export const dollars = (tokensIn: number, tokensOut: number) => (tokensIn * PRICE.in + tokensOut * PRICE.out) / 1e6;

// Two-sided exact sign test on the requests whose result differs.
export function signTest(mended: number, broke: number): number {
  const n = mended + broke;
  let term = 0.5 ** n, sum = 0;
  for (let k = 0; k <= Math.min(mended, broke); k++) {
    sum += term;
    term *= (n - k) / (k + 1);
  }
  return Math.min(1, 2 * sum);
}

export function verdictOf(mended: number, broke: number): string {
  if (signTest(mended, broke) >= 0.05) return "Too close to tell";
  return mended > broke ? "The sentence helped" : "The sentence hurt";
}

