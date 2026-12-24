import { describeChange } from "./edits";
import type { State } from "./model";

/** An open account keeps running on what was submitted until a change is submitted too. */
export type Phase = "applying" | "open" | "changing";
export const phaseOf = (s: State): Phase =>
  !s.submitted ? "applying" : describeChange(s.submitted.app, s.app).length ? "changing" : "open";
