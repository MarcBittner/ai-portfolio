export type Marker = "hba1c" | "hscrp" | "apob" | "testosterone";
export type Flag = "low" | "normal" | "high";

export const MARKER_NAMES: Record<Marker, string> = {
  hba1c: "HbA1c",
  hscrp: "hs-CRP",
  apob: "ApoB",
  testosterone: "Testosterone",
};

/** reported = value * factor + offset */
export type Conversion = { factor: number; offset: number };
export type MarkerRule = { unit: string; decimals: number; low?: number; high?: number; units: Record<string, Conversion> };
export type Rules = { dedupe: boolean; markers: Record<Marker, MarkerRule> };

export type Patch = {
  marker?: Marker;
  addUnit?: { unit: string } & Conversion;
  high?: number;
  dedupe?: boolean;
};

export type Reading = { id: number; kit: string; member: string; marker: Marker; value: number; unit: string };

export type Result = {
  readingId: number;
  kit: string;
  member: string;
  marker: Marker;
  status: "reported" | "rejected" | "duplicate";
  value: number | null;
  unit: string;
  flag: Flag | null;
  reason: string | null;
};

const same: Conversion = { factor: 1, offset: 0 };

export const BASE_RULES: Rules = {
  dedupe: false,
  markers: {
    hba1c: { unit: "%", decimals: 1, high: 5.6, units: { "%": same } },
    hscrp: { unit: "mg/L", decimals: 1, high: 3, units: { "mg/L": same, "mg/dL": { factor: 10, offset: 0 } } },
    apob: { unit: "mg/dL", decimals: 0, high: 90, units: { "mg/dL": same } },
    testosterone: {
      unit: "ng/dL",
      decimals: 0,
      low: 300,
      high: 1000,
      units: { "ng/dL": same, "nmol/L": { factor: 28.842, offset: 0 } },
    },
  },
};

export function applyPatch(rules: Rules, patch: Patch): Rules {
  const next: Rules = structuredClone(rules);
  if (patch.dedupe !== undefined) next.dedupe = patch.dedupe;
  if (patch.marker) {
    const marker = next.markers[patch.marker];
    if (patch.addUnit) {
      const { unit, factor, offset } = patch.addUnit;
      marker.units[unit] = { factor, offset };
    }
    if (patch.high !== undefined) marker.high = patch.high;
  }
  return next;
}

export function processBatch(readings: Reading[], rules: Rules): Result[] {
  const seen = new Set<string>();
  return readings.map((r) => {
    const rule = rules.markers[r.marker];
    const base = { readingId: r.id, kit: r.kit, member: r.member, marker: r.marker, unit: rule.unit };
    const key = `${r.kit}|${r.marker}`;
    if (rules.dedupe && seen.has(key)) {
      return { ...base, status: "duplicate", value: null, flag: null, reason: "Same kit and marker already reported" };
    }
    const conversion = rule.units[r.unit];
    if (!conversion) {
      return { ...base, status: "rejected", value: null, flag: null, reason: `Unit ${r.unit} is not supported` };
    }
    seen.add(key);
    const scale = 10 ** rule.decimals;
    const value = Math.round((r.value * conversion.factor + conversion.offset) * scale) / scale;
    const flag: Flag =
      rule.high !== undefined && value > rule.high ? "high" : rule.low !== undefined && value < rule.low ? "low" : "normal";
    return { ...base, status: "reported", value, flag, reason: null };
  });
}

export const LAB_COST_PER_RESULT = 4;

export type Report = { received: number; reported: number; rejected: number; duplicates: number; outOfRange: number; billed: number };

export function report(results: Result[]): Report {
  const count = (status: Result["status"]) => results.filter((r) => r.status === status).length;
  const reported = count("reported");
  return {
    received: results.length,
    reported,
    rejected: count("rejected"),
    duplicates: count("duplicate"),
    outOfRange: results.filter((r) => r.flag === "high" || r.flag === "low").length,
    billed: reported * LAB_COST_PER_RESULT,
  };
}
