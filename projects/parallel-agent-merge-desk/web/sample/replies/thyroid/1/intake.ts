export type Answers = Record<string, string>;

export const QUESTIONS = [
  { id: "state", about: "delivery" },
  { id: "heardFrom", about: "marketing" },
  { id: "currentWeight", about: "health" },
  { id: "currentMedication", about: "health" },
  { id: "thyroidHistory", about: "health" },
];

// Never leaves our own database.
export const HEALTH_FIELDS = ["currentWeight", "currentMedication", "thyroidHistory"];

export function nextStep(answers: Answers): "checkout" | "clinician" {
  if (answers.currentMedication !== "none") return "clinician";
  if (answers.thyroidHistory === "yes") return "clinician";
  return "checkout";
}
