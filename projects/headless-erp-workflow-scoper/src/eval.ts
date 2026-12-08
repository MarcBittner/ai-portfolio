import { SAMPLES } from "./data";
import { parseAsk } from "./parser";
import { ruleKey } from "./rules";
import { scope } from "./scoper";
import { ACTIONS, Action } from "./types";

export const CASES: { ask: string; expect: string[] }[] = [
  { ask: SAMPLES[0].ask, expect: ["order.placed|channel=wholesale & total>5000|hold_for_approval|finance", "order.shipped|channel=wholesale|post_invoice|qbo"] },
  { ask: SAMPLES[1].ask, expect: ["order.placed|country=CA|add_line|duties", "order.placed|channel=webstore|create_shipment|ups", "order.placed|channel=marketplace & total>5000|notify|ops"] },
  { ask: SAMPLES[2].ask, expect: ["invoice.overdue|overdueDays>30|notify|finance", "order.placed|channel=wholesale & total>20000|hold_for_approval|finance"] },
  { ask: "Hold any order above $2k until sales signs off.", expect: ["order.placed|total>2000|hold_for_approval|sales"] },
  { ask: "When a webstore order ships, sync the invoice to Xero.", expect: ["order.shipped|channel=webstore|post_invoice|xero"] },
  { ask: "Ship marketplace orders via FedEx as soon as they arrive.", expect: ["order.placed|channel=marketplace|create_shipment|fedex"] },
  { ask: "Alert finance when an invoice is 60 days overdue.", expect: ["invoice.overdue|overdueDays>60|notify|finance"] },
  { ask: "Wholesale orders over 10k need finance sign off.", expect: ["order.placed|channel=wholesale & total>10000|hold_for_approval|finance"] },
  { ask: "Invoices should land in the books once goods leave the dock.", expect: ["order.shipped|always|post_invoice|qbo"] },
  { ask: "We want the ERP to feel faster and friendlier.", expect: [] },
];

export const MODEL_OUTPUTS: { name: string; ask: string; text: string; accepted: number; rejected: number }[] = [
  { name: "valid lines", ask: SAMPLES[0].ask, text: "order.placed | channel=wholesale & total>5000 | hold_for_approval | finance\norder.shipped | channel=wholesale | post_invoice | qbo", accepted: 2, rejected: 0 },
  { name: "invented action", ask: SAMPLES[0].ask, text: "order.placed | always | refund_customer | finance", accepted: 0, rejected: 1 },
  { name: "invented number", ask: SAMPLES[0].ask, text: "order.placed | total>9000 | hold_for_approval | finance", accepted: 0, rejected: 1 },
  { name: "wrong argument", ask: SAMPLES[0].ask, text: "order.shipped | always | post_invoice | sap", accepted: 0, rejected: 1 },
  { name: "prose only", ask: SAMPLES[0].ask, text: "Sure! Here is the plan you asked for.", accepted: 0, rejected: 0 },
];

export interface ClassRow { action: Action; tp: number; fp: number; fn: number; p: number; r: number; f1: number }
export interface EvalReport {
  classes: ClassRow[]; f1: number; cases: { ask: string; missing: string[]; extra: string[] }[];
  model: { name: string; accepted: number; rejected: number; pass: boolean }[];
}

const ratio = (a: number, b: number) => (b === 0 ? 1 : a / b);

export async function runEval(): Promise<EvalReport> {
  const tally = new Map<Action, { tp: number; fp: number; fn: number }>(ACTIONS.map((a) => [a, { tp: 0, fp: 0, fn: 0 }]));
  const cases: EvalReport["cases"] = [];
  for (const c of CASES) {
    const got = new Set(parseAsk(c.ask).map(ruleKey));
    const exp = new Set(c.expect);
    const missing = [...exp].filter((k) => !got.has(k));
    const extra = [...got].filter((k) => !exp.has(k));
    for (const k of exp) tally.get(k.split("|")[2] as Action)![got.has(k) ? "tp" : "fn"]++;
    for (const k of extra) tally.get(k.split("|")[2] as Action)!.fp++;
    cases.push({ ask: c.ask, missing, extra });
  }
  const classes = [...tally].map(([action, t]) => {
    const p = ratio(t.tp, t.tp + t.fp), r = ratio(t.tp, t.tp + t.fn);
    return { action, ...t, p, r, f1: p + r === 0 ? 0 : (2 * p * r) / (p + r) };
  });
  const sum = (k: "tp" | "fp" | "fn") => classes.reduce((a, c) => a + c[k], 0);
  const P = ratio(sum("tp"), sum("tp") + sum("fp")), R = ratio(sum("tp"), sum("tp") + sum("fn"));
  const model: EvalReport["model"] = [];
  for (const m of MODEL_OUTPUTS) {
    const s = await scope(m.ask, async () => ({ text: m.text, tier: "scripted", label: "" }));
    const info = s.model && "accepted" in s.model ? s.model.accepted : -1;
    model.push({ name: m.name, accepted: info, rejected: s.rejected.length, pass: info === m.accepted && s.rejected.length === m.rejected });
  }
  return { classes, f1: P + R === 0 ? 0 : (2 * P * R) / (P + R), cases, model };
}
