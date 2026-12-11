export type Attrs = Record<string, any>;

export interface Change {
  actions: string[];
  before: Attrs | null;
  after: Attrs | null;
}

export interface ResourceChange {
  address: string;
  type: string;
  change: Change;
}

export interface Plan {
  resource_changes: ResourceChange[];
}

export interface Finding {
  rule: string;
  address: string;
  title: string;
  why: string;
  hipaa: string;
  fixable: boolean;
  patient_data: boolean;
}

export type Edits = Record<string, Attrs>;

export interface Review {
  verdict: "block" | "pass";
  checked: number;
  findings: Finding[];
}

export interface Verification {
  accepted: boolean;
  problems: string[];
  remaining?: Finding[];
  plan?: Plan;
}

export class BadPlan extends Error {}

export const isObject = (v: unknown): v is Attrs => typeof v === "object" && v !== null && !Array.isArray(v);

export const isEmpty = (v: unknown): boolean => v == null || (Array.isArray(v) && v.length === 0);

export function deepEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => deepEqual(x, b[i]));
  if (isObject(a) && isObject(b)) {
    const ka = Object.keys(a);
    return ka.length === Object.keys(b).length && ka.every((k) => k in b && deepEqual(a[k], b[k]));
  }
  return false;
}
