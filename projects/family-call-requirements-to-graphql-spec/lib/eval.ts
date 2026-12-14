import { RULE_IDS, classify, ruleSet, type RuleId } from "./rules";

export interface Labelled {
  text: string;
  rules: RuleId[];
}

export const LABELLED: Labelled[] = [
  { text: "Calls are free of charge to families.", rules: ["R1"] },
  { text: "Video calls cost the family nothing.", rules: ["R1"] },
  { text: "The program pays for every call; the family is never charged.", rules: ["R1"] },
  { text: "Families must never be billed for a call.", rules: ["R1"] },
  { text: "Call costs are program-funded.", rules: ["R1"] },
  { text: "Nothing is ever deducted from a family's wallet.", rules: ["R1"] },
  { text: "A call may only start in an approved slot.", rules: ["R2"] },
  { text: "No call connects until the facility approves the booking.", rules: ["R2"] },
  { text: "Only calls inside an approved booking are allowed.", rules: ["R2"] },
  { text: "The facility must sign off on the time first.", rules: ["R2"] },
  { text: "A family's minute balance must never go below zero.", rules: ["R3"] },
  { text: "Reject any call that would overdraw the allowance.", rules: ["R3"] },
  { text: "No family may end up with a negative balance.", rules: ["R3"] },
  { text: "A family can't talk more minutes than it was given.", rules: ["R3"] },
  { text: "Calls to a blocked contact are rejected.", rules: ["R4"] },
  { text: "Facilities can maintain a blocklist per resident.", rules: ["R4"] },
  { text: "Restricted contacts must never be reachable.", rules: ["R4"] },
  { text: "People the facility has banned cannot be called.", rules: ["R4"] },
  { text: "A call may not run longer than the booked slot.", rules: ["R5"] },
  { text: "Calls are cut off at the end of the slot.", rules: ["R5"] },
  { text: "Sessions must not exceed the scheduled time.", rules: ["R5"] },
  { text: "When time is up the call ends.", rules: ["R5"] },
  { text: "Repeating a connect request with the same key must not create two calls.", rules: ["R6"] },
  { text: "All writes are idempotent.", rules: ["R6"] },
  { text: "A retry must never create a duplicate call.", rules: ["R6"] },
  { text: "If the app resends after a dropped connection, start one call.", rules: ["R6"] },
  { text: "Families can book calls from the mobile app.", rules: [] },
  { text: "The app shows a call history.", rules: [] },
  { text: "Admins can export a monthly usage report.", rules: [] },
  { text: "Calls are free of charge and may never run longer than the booked slot.", rules: ["R1", "R5"] },
  { text: "Reject calls to blocked contacts and calls that would overdraw the allowance.", rules: ["R3", "R4"] },
  { text: "Each approved booking connects once, even if the app retries.", rules: ["R2", "R6"] },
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
