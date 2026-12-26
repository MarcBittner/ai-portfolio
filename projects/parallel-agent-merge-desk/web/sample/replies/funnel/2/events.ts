import type { Answers } from "./intake";

const MAY_LEAVE = ["state", "heardFrom"];

// Sent to the analytics tool, which is an outside company.
export function intakeEvent(step: number, answers: Answers): Record<string, unknown> {
  const safe = Object.entries(answers).filter(([field]) => MAY_LEAVE.includes(field));
  return { name: "intake_step", step, ...Object.fromEntries(safe) };
}
