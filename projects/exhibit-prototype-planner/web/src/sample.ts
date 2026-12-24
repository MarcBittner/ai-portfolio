import { parseDay } from "./calendar";
import type { Part, Project } from "./types";

const day = (text: string) => parseDay(text)!;

export function sampleProject(): Project {
  return {
    name: "Sample project Tide Hall: three interactive exhibits",
    today: day("2027-01-11"),
    opening: day("2027-04-08"),
    slipPerDay: 6_000,
    budget: 330_000,
    holidays: [day("2027-01-18"), day("2027-02-15")],
    parts: [
      {
        name: "Petal drive", exhibit: "Breathing wall", needs: [],
        drawn: { label: "240 small motors behind the petals", lead: 21, work: 12, cost: 46_000 },
        unknown: {
          question: "Do 240 motors stay quiet enough to talk next to?",
          odds: 55, fallback: { label: "60 larger motors, four petals each", lead: 21, work: 9, cost: 29_000 }, ideaValue: 45_000,
          skill: "motion", testDays: 4, testLead: 3, testCost: 1_800,
          pass: { atMost: true, limit: 42, unit: "dB", share: 90, runsPerDay: 20 },
        },
      },
      {
        name: "Visitor sensing", exhibit: "Breathing wall", needs: [],
        drawn: { label: "Depth cameras in the ceiling", lead: 10, work: 10, cost: 23_000 },
        unknown: {
          question: "Do the ceiling cameras find people in dark coats?",
          odds: 65, fallback: { label: "Pressure mats in the floor", lead: 24, work: 6, cost: 19_000 }, ideaValue: 15_000,
          skill: "vision", testDays: 3, testLead: 0, testCost: 600,
          pass: { atMost: false, limit: 0.8, unit: "confidence", share: 90, runsPerDay: 30 },
        },
      },
      {
        name: "Hand tracking", exhibit: "Storm table", needs: [],
        drawn: { label: "Infrared camera under the projector", lead: 14, work: 14, cost: 18_000 },
        unknown: {
          question: "Does the water follow a hand within 90 ms under projector light?",
          odds: 60, fallback: { label: "Touch foil under a glass top", lead: 30, work: 7, cost: 24_000 }, ideaValue: 50_000,
          skill: "vision", testDays: 4, testLead: 0, testCost: 1_200,
          pass: { atMost: true, limit: 90, unit: "ms", share: 95, runsPerDay: 40 },
        },
      },
      {
        name: "Fog screen", exhibit: "Fog gate", needs: [],
        drawn: { label: "Walk-through fog screen", lead: 35, work: 5, cost: 32_000 },
        unknown: {
          question: "Does the fog stay flat in the draught of the entrance doors?",
          odds: 50, fallback: { label: "Fine metal curtain as the screen", lead: 21, work: 4, cost: 17_000 }, ideaValue: 55_000,
          skill: "projection", testDays: 3, testLead: 7, testCost: 2_500,
          pass: { atMost: true, limit: 6, unit: "cm of sway", share: 90, runsPerDay: 25 },
        },
      },
      {
        name: "Voice pickup", exhibit: "Fog gate", needs: [],
        drawn: { label: "Microphone array, speech read on site", lead: 7, work: 12, cost: 22_000 },
        unknown: {
          question: "Is a spoken name understood in a full hall?",
          odds: 50, fallback: { label: "Name typed on a touch screen", lead: 10, work: 5, cost: 9_000 }, ideaValue: 40_000,
          skill: "sound", testDays: 3, testLead: 0, testCost: 400,
          pass: { atMost: false, limit: 0.7, unit: "match score", share: 85, runsPerDay: 40 },
        },
      },
      { name: "Wall steel", exhibit: "Breathing wall", needs: ["Petal drive"], drawn: { label: "Welded frame, powder coated", lead: 14, work: 3, cost: 38_000 } },
      { name: "Table top", exhibit: "Storm table", needs: ["Hand tracking"], drawn: { label: "Cast stone top and base", lead: 12, work: 3, cost: 21_000 } },
      { name: "Power and network", exhibit: "Site", needs: [], drawn: { label: "Electrician, permit included", lead: 30, work: 6, cost: 26_000 } },
      { name: "Show content", exhibit: "All", needs: ["Visitor sensing", "Voice pickup"], drawn: { label: "Animation and sound", lead: 0, work: 10, cost: 34_000 } },
      { name: "Site install", exhibit: "Site", needs: ["Wall steel", "Table top", "Fog screen", "Power and network"], drawn: { label: "Rigging and fit-out", lead: 0, work: 7, cost: 28_000 } },
      { name: "Tuning with visitors", exhibit: "All", needs: ["Site install", "Show content"], drawn: { label: "Soak test and rehearsals", lead: 0, work: 5, cost: 9_000 } },
    ],
    people: [
      { name: "Vision developer", skills: ["vision", "sound"], rate: 750, from: day("2027-01-11"), until: day("2027-01-22"), onProject: true },
      { name: "Motion engineer", skills: ["motion"], rate: 800, from: day("2027-01-13"), until: day("2027-04-30"), onProject: true },
      { name: "Freelance projection lead", skills: ["projection", "vision"], rate: 1_100, from: day("2027-01-14"), until: day("2027-02-12"), onProject: false },
      { name: "Freelance sound developer", skills: ["sound"], rate: 950, from: day("2027-01-25"), until: day("2027-03-31"), onProject: false },
    ],
  };
}

/** Middle reading, spread, and how many of the first log's runs miss the pass line. */
const BENCH: Record<string, { runs: number; typical: number; spread: number; misses: number; miss: number | null; column: string }> = {
  "Petal drive": { runs: 60, typical: 38.5, spread: 2.5, misses: 1, miss: 43.4, column: "level_db" },
  "Visitor sensing": { runs: 60, typical: 0.9, spread: 0.07, misses: 4, miss: null, column: "confidence" },
  "Hand tracking": { runs: 120, typical: 71, spread: 14, misses: 17, miss: 128, column: "latency_ms" },
  "Fog screen": { runs: 50, typical: 4.1, spread: 1.4, misses: 14, miss: 9.2, column: "sway_cm" },
  "Voice pickup": { runs: 80, typical: 0.84, spread: 0.1, misses: 5, miss: 0.41, column: "match_score" },
};

/** An invented log for a sample part. A second log for a part that is still open has no misses. */
export function sampleLog(part: Part): string | null {
  const bench = BENCH[part.name];
  if (!bench || sampleProject().parts.find((x) => x.name === part.name)!.unknown!.question !== part.unknown?.question) return null;
  let seed = 1009 + part.name.length + (part.tally?.total ?? 0);
  const next = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const every = part.tally ? Infinity : Math.floor(bench.runs / bench.misses);
  const digits = bench.typical < 1 ? 2 : 1;
  const rows = Array.from({ length: bench.runs }, (_, i) => {
    if ((i + 1) % every === 0 && (i + 1) / every <= bench.misses) return `${i + 1},${bench.miss ?? "lost"}`;
    return `${i + 1},${(bench.typical + (next() * 2 - 1) * bench.spread).toFixed(digits)}`;
  });
  return [`run,${bench.column}`, ...rows].join("\n");
}
