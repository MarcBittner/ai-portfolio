import type { Answer, Item } from "./rules";

export const assignment = "Grade 9 Biology · Unit 4 check: cells and energy";

export const items: Item[] = [
  { id: "q1", kind: "multi", points: 3, prompt: "Select all that are found in plant cells but not animal cells.", choices: ["Cell wall", "Mitochondrion", "Chloroplast", "Large central vacuole", "Nucleus"], key: [0, 2, 3] },
  { id: "q2", kind: "multi", points: 2, prompt: "Select all products of photosynthesis.", choices: ["Glucose", "Carbon dioxide", "Oxygen", "Sunlight"], key: [0, 2] },
  { id: "q3", kind: "numeric", points: 2, prompt: "A leaf has 500 chloroplasts per cell and 3 cells. How many chloroplasts in total?", key: 1500 },
  { id: "q4", kind: "single", points: 1, prompt: "Which organelle releases energy from glucose?", choices: ["Ribosome", "Mitochondrion", "Golgi body"], key: 1 },
];

export const sections = ["Section A", "Section B", "Section C", "Section D"];

export interface Submission {
  student: string;
  section: string;
  answers: Record<string, Answer>;
}

export function makeSubmissions(perSection = 30): Submission[] {
  let seed = 41;
  const rand = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const pick = <T>(list: T[]) => list[Math.floor(rand() * list.length)];
  return sections.flatMap((section, s) =>
    Array.from({ length: perSection }, (_, i) => ({
      student: `Student ${"ABCD"[s]}-${String(i + 1).padStart(2, "0")}`,
      section,
      answers: {
        q1: pick([[0, 2, 3], [0, 2, 3], [0, 2], [2, 3], [0, 1, 2], [0, 1, 2, 3, 4], [1, 4]]),
        q2: pick([[0, 2], [0, 2], [0], [2], [0, 2, 3], [0, 1, 2, 3], [1]]),
        q3: pick(["1500", "1500", "1500", "1,500", " 1500 ", "150", "503", "15,00"]),
        q4: pick([1, 1, 1, 0, 2]),
      },
    })),
  );
}
