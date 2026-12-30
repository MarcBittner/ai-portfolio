import type { Docket, Line } from "./claim";

export const lines: Line[] = [
  { id: "03-30", name: "Elevated deck concrete", unit: "cy", rate: 41500, scheduled: 640, prior: 560, words: ["deck", "slab"] },
  { id: "03-20", name: "Footings and grade beams", unit: "cy", rate: 36000, scheduled: 310, prior: 268, words: ["footing", "grade beam"] },
  { id: "03-41", name: "Wall formwork", unit: "sf", rate: 1450, scheduled: 9200, prior: 6100, words: ["formwork", "wall form"] },
  { id: "33-10", name: "Storm drain pipe", unit: "lf", rate: 8800, scheduled: 900, prior: 610, words: ["pipe", "drain"] },
  { id: "05-52", name: "Guardrail posts", unit: "ea", rate: 18500, scheduled: 120, prior: 40, words: ["guardrail", "post"] },
];

export const rates: Record<string, number> = { Ana: 4600, Ben: 3900, Cruz: 4200, Dee: 3900, Eli: 5100 };

const d = (id: string, date: string, crew: string, lineId: string | null, qty: number, unit: Docket["unit"], signedBy: string | null, workers: [string, number][]): Docket => ({
  id, date, crew, lineId, qty, unit, signedBy, workers: workers.map(([name, hours]) => ({ name, hours })),
});

export const dockets: Docket[] = [
  d("FD-101", "2026-12-07", "A", "03-30", 46, "cy", "R. Ortiz", [["Ana", 10.5], ["Ben", 10.5]]),
  d("FD-102", "2026-12-08", "B", "33-10", 120, "lf", "R. Ortiz", [["Cruz", 9], ["Dee", 9]]),
  d("FD-103", "2026-12-09", "A", "03-30", 18, "cy", null, [["Ana", 9], ["Ben", 9]]),
  d("FD-104", "2026-12-09", "B", "33-10", 95, "lf", "M. Shah", [["Cruz", 8], ["Dee", 8]]),
  d("FD-105", "2026-12-09", "B", "33-10", 95, "lf", "M. Shah", [["Cruz", 8], ["Dee", 8]]),
  d("FD-106", "2026-12-12", "C", null, 14, "ea", "R. Ortiz", [["Eli", 6]]),
  d("FD-107", "2026-12-14", "A", "03-30", 52, "cy", "R. Ortiz", [["Ana", 11], ["Ben", 11]]),
  d("FD-108", "2026-12-15", "C", "03-41", 1200, "sf", "M. Shah", [["Eli", 9.5]]),
  d("FD-109", "2026-12-16", "B", "03-20", 30, "lf", "R. Ortiz", [["Cruz", 8.5], ["Dee", 8.5]]),
];

export const sampleMessage = "12/17 crew A poured 24 cy deck level 3. Ana 9.5h, Ben 9.5h. signed by R. Ortiz";
