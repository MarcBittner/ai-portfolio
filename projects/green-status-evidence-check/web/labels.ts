import { longDate } from "../src/format.js";
import type { Milestone } from "../src/types.js";

export const checkLabel = (team: string) => `Check ${team}`;
export const slipLabel = (p: NonNullable<Milestone["platform"]>, slipped: boolean) =>
  slipped ? `Put Platform back to ${longDate(p.promised)}` : `Slip Platform to ${longDate(p.slipped)}`;
