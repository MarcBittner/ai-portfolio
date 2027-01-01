import type { SchoolStatus, Student } from "./engine";

/** An invented trial: 44 schools in 4 districts, half assigned to the tool, seen in week 14. Same rows on each call. */
export function sampleTrial(): Student[] {
  let x = 406;
  const rnd = () => (x = (x * 48271) % 2147483647) / 2147483647;
  const normal = () => Math.sqrt(-2 * Math.log(rnd())) * Math.cos(2 * Math.PI * rnd());
  const districts: [string, number][] = [["Alder", 6], ["Brook", 6], ["Cedar", 5], ["Dell", 5]];
  const fate: Record<string, { status?: SchoolStatus; use?: number; chatbot?: number; level?: number }> = {
    "Alder T2": { status: "left", level: -0.45 }, "Brook T5": { status: "left", level: -0.35 }, "Cedar T1": { status: "left", level: -0.5 },
    "Dell T4": { status: "gone", level: -0.4 }, "Brook C3": { status: "left", level: -0.1 },
    "Alder T5": { use: 0.06, level: -0.55 }, "Cedar T4": { use: 0.06, level: -0.5 }, "Dell T2": { use: 0.05, level: -0.45 },
    "Alder C4": { chatbot: 0.62, level: 0.5 }, "Brook C1": { chatbot: 0.55, level: 0.45 }, "Cedar C5": { chatbot: 0.58, level: 0.55 }, "Dell C3": { chatbot: 0.6, level: 0.45 },
  };
  const rows: Student[] = [];
  for (const [district, pairs] of districts)
    for (const arm of ["T", "C"])
      for (let j = 1; j <= pairs; j++) {
        const school = `${district} ${arm}${j}`, f = fate[school] ?? {}, tool = arm === "T";
        const level = f.level ?? (tool ? 0.3 : -0.06) + 0.28 * normal();
        const use = f.use ?? 0.72 + 0.16 * rnd(), chatbot = f.chatbot ?? 0.04 + 0.12 * rnd();
        const size = 44 + Math.floor(17 * rnd());
        for (let i = 1; i <= size; i++) {
          const weekly = !tool ? 0 : f.status ? 14 * rnd() : rnd() < use ? 33 + 27 * rnd() : 20 * rnd();
          const stopped = f.status !== undefined;
          rows.push({
            student: `${school.replace(" ", "-")}-${String(i).padStart(2, "0")}`, school, district, tool, schoolStatus: f.status ?? "in",
            enrolled: rnd() > (tool ? 0.07 : 0.06), learner: rnd() < 0.19, pretest: Math.round(100 * (level + 0.93 * normal())) / 100 + 0,
            minutesNamed: Math.round(weekly * 9), minutesUpdated: stopped ? 0 : Math.round(weekly * 5),
            chatbot: rnd() < (tool ? 0.15 : chatbot),
          });
        }
      }
  return rows;
}
