export const SYMPTOMS = ["nausea", "diarrhoea", "fatigue", "pain", "mouthSores", "breathlessness", "tingling"] as const;
export type Symptom = (typeof SYMPTOMS)[number];
export type Grades = Record<Symptom, number>;
export type Level = "red" | "amber" | "green";

export const LABELS: Record<Symptom, string> = {
  nausea: "Nausea or vomiting",
  diarrhoea: "Diarrhoea",
  fatigue: "Tiredness",
  pain: "Pain",
  mouthSores: "Sore mouth",
  breathlessness: "Breathlessness",
  tingling: "Tingling in hands or feet",
};
export const GRADE_WORDS = ["none", "mild", "moderate", "severe"];

/** Hours a nurse has to review a check-in. Invented demo targets, not clinical guidance. */
export const TARGET_HOURS: Record<Level, number | null> = { red: 1, amber: 24, green: null };

export function assertReading(temperature: number, grades: Grades): void {
  if (!Number.isFinite(temperature) || temperature < 34 || temperature > 43) {
    throw new Error("Temperature must be between 34.0 and 43.0 C.");
  }
  for (const s of SYMPTOMS) {
    const g = grades[s];
    if (!Number.isInteger(g) || g < 0 || g > 3) throw new Error(`${LABELS[s]} must be a grade from 0 to 3.`);
  }
}

export function triage(temperature: number, grades: Grades, previous?: Grades): { level: Level; reasons: string[] } {
  const red: string[] = [];
  const amber: string[] = [];
  if (temperature >= 38) red.push(`Temperature ${temperature.toFixed(1)} C during treatment: possible infection`);
  else if (temperature >= 37.5) amber.push(`Temperature ${temperature.toFixed(1)} C is raised`);
  for (const s of SYMPTOMS) {
    const g = grades[s];
    const word = `${LABELS[s]} is ${GRADE_WORDS[g]}`;
    if (g === 3 || (s === "breathlessness" && g === 2)) red.push(word);
    else if (g === 2) amber.push(word);
    else if (previous && g - previous[s] >= 1 && g > 0) amber.push(`${LABELS[s]} is new or worse since the last check-in`);
  }
  if (red.length) return { level: "red", reasons: [...red, ...amber] };
  if (amber.length) return { level: "amber", reasons: amber };
  return { level: "green", reasons: ["No symptom crossed a threshold"] };
}
