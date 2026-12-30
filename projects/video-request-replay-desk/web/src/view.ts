import type { Check, Compared } from "./api";

export const score = (checks: Check[]) => `${checks.filter((c) => c.passed).length} of ${checks.length} checks pass`;

export const chance = (c: Compared) =>
  c.fixed + c.broke === 0 ? "nothing changed" : c.p < 0.001 ? "chance under 0.1%" : `chance ${(c.p * 100).toFixed(1)}%`;
