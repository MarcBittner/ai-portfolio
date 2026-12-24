import type { Rules } from "./types";

export const defaultRules: Rules = {
  minSaving: 0.2,
  handoverLoss: 0.25,
  hourFloor: 150,
  minLiveDays: 4,
  laterWeight: 0.25,
  work: { Paid: { days: 2, hours: 6 }, Content: { days: 6, hours: 20 }, Creator: { days: 10, hours: 28 } },
};
