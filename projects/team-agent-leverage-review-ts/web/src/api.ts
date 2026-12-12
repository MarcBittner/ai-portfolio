export async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  const body = await r.json();
  if (!r.ok) throw new Error(body.detail ?? String(r.status));
  return body as T;
}

export interface Brief { strength: string; growth: string; ask: string; cites: string[] }
export interface Measure {
  uid: string; n: number; n_assisted: number; claimed_pct: number; verdict: string; reason: string;
  median_assisted_h?: number; median_plain_h?: number; adjusted_saving_pct?: number;
  adjusted_ci_pct?: [number, number]; fix_rate_assisted_pct?: number; fix_rate_plain_pct?: number;
  tests_assisted_pct?: number; tests_plain_pct?: number; claim_holds?: boolean;
}
export interface Pr { id: string; week: number; assisted: boolean; cycle_h: number; fix_h: number }
export const PEOPLE: [string, string][] = [
  ["priya", "Priya N."], ["marcus", "Marcus T."], ["dana", "Dana K."], ["wen", "Wen L."],
  ["ana", "Ana S."], ["theo", "Theo R."], ["sam", "Sam O."],
];
