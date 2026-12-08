import { RULE_IDS, classify, ruleSet, type RuleId } from "./rules";

export interface Labelled {
  text: string;
  rules: RuleId[];
}

export const LABELLED: Labelled[] = [
  { text: "Client funds go into the trust account, never the operating account.", rules: ["R1"] },
  { text: "We must keep retainers segregated from firm money at all times.", rules: ["R1"] },
  { text: "Retainers are held apart from the firm's own money.", rules: ["R1"] },
  { text: "Commingling client and firm funds is prohibited.", rules: ["R1"] },
  { text: "Money for future work sits in an IOLTA account.", rules: ["R1"] },
  { text: "Payments are collected on behalf of the client and kept off the firm's books.", rules: ["R1"] },
  { text: "Release money to the firm only after the invoice is approved.", rules: ["R2"] },
  { text: "Only earned fees may leave trust, up to the approved invoice.", rules: ["R2"] },
  { text: "Transfers to operating are limited to an approved invoice amount.", rules: ["R2"] },
  { text: "The firm cannot pull funds before the partner signs off on the bill.", rules: ["R2"] },
  { text: "A trust balance must never go below zero for any client.", rules: ["R3"] },
  { text: "Reject any transfer that would overdraw a client's ledger.", rules: ["R3"] },
  { text: "No client may end up with a negative balance.", rules: ["R3"] },
  { text: "A client sub-ledger can't drop under zero.", rules: ["R3"] },
  { text: "Processing fees are paid from the operating account.", rules: ["R4"] },
  { text: "Card fees never come from client funds.", rules: ["R4"] },
  { text: "The firm absorbs the card network's cut.", rules: ["R4"] },
  { text: "Operating covers all fees charged by the processor.", rules: ["R4"] },
  { text: "Refunds are limited to the client's unearned trust balance.", rules: ["R5"] },
  { text: "A refund may not exceed what is still unearned.", rules: ["R5"] },
  { text: "Refunds can only return money the firm has not yet earned.", rules: ["R5"] },
  { text: "Clients cancelling get back whatever has not been billed.", rules: ["R5"] },
  { text: "Repeating a request with the same key must not post twice.", rules: ["R6"] },
  { text: "All writes are idempotent.", rules: ["R6"] },
  { text: "A retry must never create a duplicate payment.", rules: ["R6"] },
  { text: "If the network drops and the app tries again, charge once.", rules: ["R6"] },
  { text: "Clients can pay by card or ACH.", rules: [] },
  { text: "The portal shows a receipt after every payment.", rules: [] },
  { text: "Firm admins can export a monthly statement.", rules: [] },
  { text: "Retainers are held in trust and fees come from operating.", rules: ["R1", "R4"] },
  { text: "Refunds exceeding the negative balance limit are rejected.", rules: ["R3", "R5"] },
  { text: "Make each approved invoice settle once, even if the request is retried.", rules: ["R2", "R6"] },
];

export interface ClassScore {
  rule: RuleId;
  tp: number;
  fp: number;
  fn: number;
  precision: number;
  recall: number;
}

export interface EvalReport {
  n: number;
  perRule: ClassScore[];
  macroPrecision: number;
  macroRecall: number;
  gate: { minPrecision: number; minRecall: number; pass: boolean };
}

const r3 = (x: number) => Math.round(x * 1000) / 1000;

export function runEval(minPrecision = 0.9, minRecall = 0.5): EvalReport {
  const perRule: ClassScore[] = RULE_IDS.map((rule) => {
    let tp = 0, fp = 0, fn = 0;
    for (const item of LABELLED) {
      const pred = ruleSet(classify(item.text)).includes(rule);
      const gold = item.rules.includes(rule);
      if (pred && gold) tp++;
      else if (pred) fp++;
      else if (gold) fn++;
    }
    return {
      rule, tp, fp, fn,
      precision: tp + fp ? r3(tp / (tp + fp)) : 1,
      recall: tp + fn ? r3(tp / (tp + fn)) : 1,
    };
  });
  const macroPrecision = r3(perRule.reduce((s, c) => s + c.precision, 0) / perRule.length);
  const macroRecall = r3(perRule.reduce((s, c) => s + c.recall, 0) / perRule.length);
  return {
    n: LABELLED.length,
    perRule,
    macroPrecision,
    macroRecall,
    gate: { minPrecision, minRecall, pass: macroPrecision >= minPrecision && macroRecall >= minRecall },
  };
}
