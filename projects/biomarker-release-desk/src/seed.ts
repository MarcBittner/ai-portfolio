import type { Example } from "./gates.js";
import type { Marker, Patch, Reading } from "./rules.js";

export const ENGINEERS = ["Priya", "Marcus", "Dana"] as const;

export type SeedChange = {
  id: number;
  title: string;
  spec: string;
  author: string;
  agent: string;
  examples: Example[];
  patch: Patch;
  deployed?: boolean;
};

export const CHANGES: SeedChange[] = [
  {
    id: 1,
    title: "Accept HbA1c in mmol/mol from the new lab partner",
    spec: "The new lab partner sends HbA1c in mmol/mol. Report it as a percentage: % = 0.09148 x mmol/mol + 2.152.",
    author: "Priya",
    agent: "Coding agent wrote draft 1",
    examples: [
      { name: "48 mmol/mol is 6.5 %, high", marker: "hba1c", value: 48, unit: "mmol/mol", expect: { value: 6.5, flag: "high" } },
      { name: "31 mmol/mol is 5.0 %, normal", marker: "hba1c", value: 31, unit: "mmol/mol", expect: { value: 5, flag: "normal" } },
    ],
    patch: { marker: "hba1c", addUnit: { unit: "mmol/mol", factor: 0.09148, offset: 0 } },
  },
  {
    id: 2,
    title: "Flag hs-CRP above 2.0 mg/L instead of 3.0",
    spec: "The medical team wants inflammation flagged earlier: hs-CRP above 2.0 mg/L is high.",
    author: "Marcus",
    agent: "Coding agent wrote draft 1",
    examples: [
      { name: "2.4 mg/L is high", marker: "hscrp", value: 2.4, unit: "mg/L", expect: { value: 2.4, flag: "high" } },
      { name: "2.0 mg/L stays normal", marker: "hscrp", value: 2, unit: "mg/L", expect: { value: 2, flag: "normal" } },
    ],
    patch: { marker: "hscrp", high: 2 },
  },
  {
    id: 3,
    title: "Stop reporting and billing a re-uploaded kit twice",
    spec: "A lab sometimes uploads the same kit again. Report each kit and marker once.",
    author: "Dana",
    agent: "Written by hand",
    examples: [{ name: "Same kit uploaded twice gives 1 result", marker: "apob", value: 80, unit: "mg/dL", copies: 2, expectReported: 1 }],
    patch: { dedupe: true },
  },
  {
    id: 4,
    title: "Accept ApoB in g/L",
    spec: "One lab sends ApoB in g/L. Report it in mg/dL.",
    author: "Dana",
    agent: "Coding agent wrote draft 1",
    examples: [{ name: "1.1 g/L is 110 mg/dL, high", marker: "apob", value: 1.1, unit: "g/L", expect: { value: 110, flag: "high" } }],
    patch: { marker: "apob", addUnit: { unit: "g/L", factor: 100, offset: 0 } },
    deployed: true,
  },
];

/** Invented readings: 30 kits, four markers each, plus a few re-uploads. */
export function seedReadings(): Omit<Reading, "id">[] {
  const out: Omit<Reading, "id">[] = [];
  for (let i = 0; i < 30; i++) {
    const kit = `KIT-${1001 + i}`;
    const member = `Member ${String(i + 1).padStart(2, "0")}`;
    const add = (marker: Marker, value: number, unit: string) => out.push({ kit, member, marker, value, unit });
    const partner = i % 5 === 0;
    add("hba1c", partner ? 30 + (i % 7) * 4 : 4.8 + ((i * 3) % 14) / 10, partner ? "mmol/mol" : "%");
    add("hscrp", ((i * 7) % 45) / 10 + 0.3, "mg/L");
    add("apob", i % 6 === 2 ? (70 + ((i * 11) % 50)) / 100 : 60 + ((i * 13) % 60), i % 6 === 2 ? "g/L" : "mg/dL");
    add("testosterone", i % 4 === 1 ? 9 + (i % 20) : 260 + ((i * 47) % 600), i % 4 === 1 ? "nmol/L" : "ng/dL");
  }
  for (const i of [6, 25, 50, 75, 101]) out.push({ ...out[i]! });
  return out;
}
