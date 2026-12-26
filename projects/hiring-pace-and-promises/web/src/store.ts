import { readPlan, writePlan, type Tables } from "./engine/csv";
import { DEFAULT_RULES, buddyFits, type Plan, type Rules } from "./engine/model";
import { samplePlan } from "./engine/sample";

const KEY = "hiring-pace-plan";

/** Allowed range and wording for each rule the visitor can change. */
export const RULE_FIELDS: { key: keyof Rules; label: string; min: number; max: number; step: number }[] = [
  { key: "buddyWeeks", label: "Weeks a new engineer needs a buddy", min: 1, max: 26, step: 1 },
  { key: "buddyShare", label: "Part of a buddy's week that takes (0.25 is a quarter)", min: 0, max: 1, step: 0.05 },
  { key: "perBuddy", label: "New people one buddy can take at a time", min: 1, max: 3, step: 1 },
  { key: "sharedHours", label: "Working hours a pair must share each day", min: 0, max: 8, step: 1 },
  { key: "rampWeeks", label: "Weeks until a new engineer does full work", min: 0, max: 52, step: 1 },
  { key: "noBuddyStretch", label: "How much longer that takes without a buddy (1.5 is half again)", min: 1, max: 3, step: 0.1 },
  { key: "reports", label: "Reports one manager can carry", min: 1, max: 20, step: 1 },
  { key: "managerSettles", label: "Weeks before a new manager takes reports", min: 0, max: 26, step: 1 },
  { key: "interviewLoad", label: "Engineer-weeks of interviews for one hire", min: 0, max: 8, step: 0.5 },
  { key: "leadWeeks", label: "Weeks from opening a seat to the first day", min: 8, max: 40, step: 1 },
  { key: "clearanceWeeks", label: "Weeks a clearance takes after the first day", min: 0, max: 78, step: 1 },
];

const goodRules = (rules: unknown): rules is Rules =>
  typeof rules === "object" && rules !== null &&
  RULE_FIELDS.every(({ key, min, max }) => {
    const v = (rules as Record<string, unknown>)[key];
    return typeof v === "number" && v >= min && v <= max;
  }) && buddyFits(rules as Rules);

export function save(plan: Plan) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ monday: plan.monday, targetWeek: plan.targetWeek, rules: plan.rules, tables: writePlan(plan) }));
  } catch {
    // Private windows can refuse storage; the page then works without memory.
  }
}

export const forget = () => {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // As above.
  }
};

export function restore(): Plan {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "null") as { monday: string; targetWeek: number; rules: unknown; tables: Tables } | null;
    if (kept && Number.isInteger(kept.targetWeek) && kept.targetWeek >= 12 && kept.targetWeek <= 78) {
      const { plan } = readPlan(kept.tables, kept.monday, kept.targetWeek, goodRules(kept.rules) ? kept.rules : DEFAULT_RULES);
      if (plan) return plan;
    }
  } catch {
    // A damaged copy is replaced by the sample.
  }
  return samplePlan();
}
