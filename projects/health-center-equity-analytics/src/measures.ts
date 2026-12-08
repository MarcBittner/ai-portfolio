import { Patient, PATIENTS } from "./data";

export const MEASURES = {
  diabetes_a1c_poor_control: {
    label: "Diabetes: HbA1c poor control (>9%)",
    lowerIsBetter: true,
    eligible: (p: Patient) => p.diabetes && p.age >= 18 && p.age <= 75,
    met: (p: Patient) => p.a1c_poor,
  },
  blood_pressure_control: {
    label: "Hypertension: blood pressure controlled (<140/90)",
    lowerIsBetter: false,
    eligible: (p: Patient) => p.hypertension && p.age >= 18 && p.age <= 85,
    met: (p: Patient) => p.bp_controlled,
  },
  cervical_cancer_screening: {
    label: "Cervical cancer screening (women 24-64)",
    lowerIsBetter: false,
    eligible: (p: Patient) => p.sex === "Female" && p.age >= 24 && p.age <= 64,
    met: (p: Patient) => p.cervical_screened,
  },
  colorectal_cancer_screening: {
    label: "Colorectal cancer screening (ages 45-75)",
    lowerIsBetter: false,
    eligible: (p: Patient) => p.age >= 45 && p.age <= 75,
    met: (p: Patient) => p.colorectal_screened,
  },
} as const;

export type MeasureId = keyof typeof MEASURES;
export const MEASURE_IDS = Object.keys(MEASURES) as MeasureId[];

export const DIMENSIONS = ["race_ethnicity", "language", "insurance", "site", "age_band", "sex"] as const;
export type Dimension = (typeof DIMENSIONS)[number];

export interface Spec {
  measure: MeasureId;
  by: Dimension | "none";
  filters: Partial<Record<Dimension, string>>;
}

export const MIN_CELL = 11;
export const GAP_POINTS = 5;
export const GAP_MIN_N = 30;

export interface Row {
  group: string;
  n: number;
  numerator: number | null;
  rate: number | null;
  ci: [number, number] | null;
  suppressed: boolean;
  gapPoints: number | null;
  flagged: boolean;
}

export interface Result {
  measure: MeasureId;
  label: string;
  lowerIsBetter: boolean;
  by: string;
  filters: Spec["filters"];
  overall: Row;
  rows: Row[];
  note: string;
}

export function wilson(k: number, n: number): [number, number] {
  const z = 1.96;
  const p = k / n;
  const d = 1 + (z * z) / n;
  const c = (p + (z * z) / (2 * n)) / d;
  const h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return [Math.max(0, c - h), Math.min(1, c + h)];
}

const pct = (x: number) => Math.round(x * 1000) / 10;

function row(group: string, ps: Patient[], m: (typeof MEASURES)[MeasureId]): Row {
  const n = ps.length;
  if (n < MIN_CELL) return { group, n, numerator: null, rate: null, ci: null, suppressed: true, gapPoints: null, flagged: false };
  const k = ps.filter(m.met).length;
  const [lo, hi] = wilson(k, n);
  return { group, n, numerator: k, rate: pct(k / n), ci: [pct(lo), pct(hi)], suppressed: false, gapPoints: null, flagged: false };
}

export function compute(spec: Spec, patients: Patient[] = PATIENTS): Result {
  const m = MEASURES[spec.measure];
  let pop = patients.filter(m.eligible);
  for (const [dim, val] of Object.entries(spec.filters)) pop = pop.filter((p) => p[dim as Dimension] === val);
  const overall = row("All eligible", pop, m);
  const rows: Row[] = [];
  if (spec.by !== "none") {
    const groups = [...new Set(pop.map((p) => p[spec.by as Dimension]))].sort();
    for (const g of groups) rows.push(row(g, pop.filter((p) => p[spec.by as Dimension] === g), m));
    for (const r of rows) {
      if (r.suppressed || overall.rate === null || r.rate === null) continue;
      r.gapPoints = Math.round((r.rate - overall.rate) * 10) / 10;
      const worse = m.lowerIsBetter ? r.gapPoints : -r.gapPoints;
      r.flagged = worse >= GAP_POINTS && r.n >= GAP_MIN_N;
    }
  }
  const hidden = rows.filter((r) => r.suppressed).length;
  const note =
    (overall.suppressed ? `Fewer than ${MIN_CELL} eligible patients: no rate is shown. ` : "") +
    (hidden ? `${hidden} group(s) have fewer than ${MIN_CELL} patients and are suppressed. ` : "") +
    (rows.some((r) => r.flagged) ? `Flagged = at least ${GAP_POINTS} points worse than overall with n >= ${GAP_MIN_N}.` : "");
  return { measure: spec.measure, label: m.label, lowerIsBetter: m.lowerIsBetter, by: spec.by, filters: spec.filters, overall, rows, note: note.trim() };
}

export function facts(r: Result): string[] {
  const out = [`${r.label}: overall ${r.overall.suppressed ? "suppressed" : r.overall.rate + "%"} of ${r.overall.n} eligible patients.`];
  for (const x of r.rows) if (!x.suppressed) out.push(`${x.group}: ${x.rate}% (n=${x.n})${x.flagged ? " flagged" : ""}.`);
  return out;
}
