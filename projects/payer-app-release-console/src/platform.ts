import { CLAIMS, Claim, DATASETS, MINUTES_ON_RECORD } from "./data";

export interface Gap { id: number; dataset: string; field: string; need: string; status: "flagged to platform team" }

export class Platform {
  gaps: Gap[] = [];
  calls: { dataset: string; fields: string[]; ok: boolean }[] = [];

  query(dataset: string, fields: string[]): Record<string, unknown>[] | { gap: Gap } {
    const ds = DATASETS.find((d) => d.name === dataset);
    const missing = fields.filter((f) => !ds || !ds.fields.includes(f));
    if (!ds || missing.length) {
      this.calls.push({ dataset, fields, ok: false });
      const field = missing[0] ?? fields[0] ?? "?";
      const existing = this.gaps.find((g) => g.dataset === dataset && g.field === field);
      if (existing) return { gap: existing };
      const gap: Gap = { id: this.gaps.length + 1, dataset, field, need: `${dataset}.${field} is not exposed through the platform abstraction`, status: "flagged to platform team" };
      this.gaps.push(gap);
      return { gap };
    }
    this.calls.push({ dataset, fields, ok: true });
    if (dataset === "claims.encounter") return Object.entries(MINUTES_ON_RECORD).map(([id, m]) => ({ id, minutesOnRecord: m }));
    return CLAIMS.map((c) => Object.fromEntries(fields.map((f) => [f, c[f as keyof Claim]])));
  }
}
