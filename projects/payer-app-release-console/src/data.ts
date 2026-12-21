export interface Claim {
  id: string; member: string; provider: string; code: string; billed: number; day: number;
  units: number; bundledWith?: string; payerNote: string;
}

export const CLAIMS: Claim[] = [
  { id: "C-1001", member: "M-204", provider: "P-17", code: "99213", billed: 140, day: 3, units: 1, payerNote: "routine visit" },
  { id: "C-1002", member: "M-204", provider: "P-17", code: "99213", billed: 140, day: 3, units: 1, payerNote: "routine visit" },
  { id: "C-1003", member: "M-311", provider: "P-02", code: "99215", billed: 410, day: 5, units: 1, payerNote: "high-complexity visit, 9 min on record" },
  { id: "C-1004", member: "M-311", provider: "P-02", code: "80053", billed: 60, day: 5, units: 1, bundledWith: "80048", payerNote: "panel billed with its own components" },
  { id: "C-1005", member: "M-311", provider: "P-02", code: "80048", billed: 45, day: 5, units: 1, bundledWith: "80053", payerNote: "component of C-1004" },
  { id: "C-1006", member: "M-118", provider: "P-09", code: "97110", billed: 95, day: 8, units: 12, payerNote: "therapy, 12 units in one visit" },
  { id: "C-1007", member: "M-452", provider: "P-31", code: "99213", billed: 135, day: 9, units: 1, payerNote: "routine visit" },
  { id: "C-1008", member: "M-452", provider: "P-31", code: "36415", billed: 12, day: 9, units: 1, payerNote: "blood draw" },
  { id: "C-1009", member: "M-077", provider: "P-17", code: "99215", billed: 395, day: 11, units: 1, payerNote: "high-complexity visit, 40 min on record" },
  { id: "C-1010", member: "M-390", provider: "P-44", code: "99213", billed: 138, day: 12, units: 1, payerNote: "routine visit" },
];

export const MINUTES_ON_RECORD: Record<string, number> = { "C-1003": 9, "C-1009": 40 };
export const UNIT_LIMIT: Record<string, number> = { "97110": 4 };

export interface Dataset { name: string; fields: string[]; owner: string }
export const DATASETS: Dataset[] = [
  { name: "claims.line", fields: ["id", "member", "provider", "code", "billed", "day", "units", "bundledWith", "payerNote"], owner: "data platform" },
  { name: "claims.encounter", fields: ["id", "minutesOnRecord"], owner: "data platform" },
];
