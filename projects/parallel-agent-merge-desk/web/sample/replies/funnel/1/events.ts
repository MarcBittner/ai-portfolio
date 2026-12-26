import type { Answers } from "./intake";

// Sent to the analytics tool, which is an outside company.
export function intakeEvent(step: number, answers: Answers): Record<string, unknown> {
  return { name: "intake_step", step };
}
