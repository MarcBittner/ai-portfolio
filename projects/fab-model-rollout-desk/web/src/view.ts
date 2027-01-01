export interface Settings {
  work: string[]; eng: number; ds: number; promised: string[];
  max_false: Record<string, number>; costs: Record<string, [number, number]>;
}

export const KINDS: { id: string; label: string }[] = [
  { id: 'window', label: 'Fix which readings the product takes (once for all fabs)' },
  { id: 'own', label: 'Fit the model to one fab’s good wafers' },
  { id: 'raise', label: 'Raise the alarm limit at one fab' },
  { id: 'keep', label: 'Keep today’s limits on at one fab' },
  { id: 'upgrade', label: 'Upgrade one fab' },
];

export const fresh = (): Settings => ({
  work: [], eng: 8, ds: 5, promised: ['dun'], max_false: {},
  costs: { window: [4, 1], own: [1, 3], raise: [0, 1], keep: [3, 0], upgrade: [6, 0] },
});

/** What was saved in this tab, or the sample when it is missing or damaged. */
export function restore(saved: string | null): Settings {
  const s = fresh();
  try {
    const got = JSON.parse(saved ?? 'null');
    if (!got || !Array.isArray(got.work) || !Array.isArray(got.promised)) return s;
    if (typeof got.eng !== 'number' || typeof got.ds !== 'number') return s;
    return { ...s, ...got, costs: { ...s.costs, ...got.costs } };
  } catch {
    return s;
  }
}

/** A typed number, or null when it is not usable. Empty is not zero. */
export function typed(text: string, max: number): number | null {
  const n = Number(text.trim().replace(',', '.'));
  return text.trim() === '' || !Number.isFinite(n) || n < 0 || n > max ? null : n;
}

/** Gives one fab exactly this work. The shared fix goes with it, for every fab. */
export function choose(work: string[], fab: string, wanted: string[], sharedMatters: boolean): string[] {
  const others = work.filter(w => !w.endsWith(':' + fab) && !(w === 'window' && sharedMatters));
  return [...new Set([...others, ...wanted])];
}

export const linear = (d0: number, d1: number, r0: number, r1: number) => (v: number) =>
  r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);

/** Powers of ten that cover the scores and the limit. */
export function decades(values: number[]): number[] {
  const low = Math.floor(Math.log10(Math.min(...values)));
  const high = Math.max(low + 1, Math.ceil(Math.log10(Math.max(...values))));
  return Array.from({ length: high - low + 1 }, (_, i) => 10 ** (low + i));
}

export const nearest = (xs: number[], x: number) =>
  xs.reduce((best, v, i) => (Math.abs(v - x) < Math.abs(xs[best] - x) ? i : best), 0);

export const days = (n: number, who: string) => `${n} ${who} day${n === 1 ? '' : 's'}`;
