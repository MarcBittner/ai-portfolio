import { Rule } from "./types";

export interface Module { id: string; name: string; covers: string[] }

export const LIBRARY: Module[] = [
  { id: "approval-gate", name: "Order approval gate", covers: ["order.placed|hold_for_approval"] },
  { id: "ledger-sync", name: "Accounting ledger sync", covers: ["order.shipped|post_invoice"] },
  { id: "cross-border", name: "Cross-border landed cost", covers: ["order.placed|add_line"] },
  { id: "overdue-dunning", name: "Overdue dunning", covers: ["invoice.overdue|notify"] },
];

export interface Fit { rule: number; module: Module | null; note: string }

export function productize(rules: Rule[]): Fit[] {
  return rules.map((r, rule) => {
    const m = LIBRARY.find((l) => l.covers.includes(`${r.trigger}|${r.action}`)) ?? null;
    return {
      rule, module: m,
      note: m ? `configure "${m.name}" with these parameters` : "no module yet: bespoke build, candidate to extract after the second customer asks for it",
    };
  });
}
