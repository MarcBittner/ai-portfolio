import type { Rule, Settings } from "./engine";

export const RULES: Record<string, Rule> = {
  incident: "run", "service request": "run", "vendor update": "run", "security fix": "run", defect: "warranty", build: "change",
};
export const START: Settings = {
  cover: 2, warranty: 4, cap: 20000, freeze: [12], rate: 150, runBudget: 115000, changeBudget: 330000, choice: {}, rules: RULES,
};
