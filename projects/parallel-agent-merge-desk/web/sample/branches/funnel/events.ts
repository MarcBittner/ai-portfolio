import { HEALTH_FIELDS } from "./intake";
import type { Answers } from "./intake";

// Sent to the analytics tool, which is an outside company.
export function intakeEvent(step: number, answers: Answers): Record<string, unknown> {
  const safe = Object.entries(answers).filter(([field]) => !HEALTH_FIELDS.includes(field));
  return { name: "intake_step", step, ...Object.fromEntries(safe) };
}
