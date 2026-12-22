export type Marker = 'hs-CRP' | 'Testosterone' | 'HbA1c' | 'ApoB';
export type Flag = 'low' | 'in range' | 'high';
export interface Reading { sample: string; marker: Marker; value: number; unit: string; upload: number }
export interface Result { sample: string; marker: Marker; value: number; flag: Flag }

export interface Config {
  units: Record<string, number>;
  foldUnitCase: boolean;
  ifccHbA1c: boolean;
  ranges: Record<Marker, [number, number]>;
  duplicates: 'keep-all' | 'keep-first' | 'keep-latest';
}

export const BASE: Config = {
  units: { 'hs-CRP|mg/L': 1, 'Testosterone|ng/dL': 1, 'HbA1c|%': 1, 'ApoB|mg/dL': 1 },
  foldUnitCase: false,
  ifccHbA1c: false,
  ranges: { 'hs-CRP': [0, 3], Testosterone: [264, 916], HbA1c: [4, 5.6], ApoB: [40, 100] },
  duplicates: 'keep-all',
};

export function run(cfg: Config, readings: Reading[]): { results: Result[]; rejected: Reading[] } {
  const rejected: Reading[] = [];
  const kept = new Map<string, Result>();
  const factors = new Map(Object.entries(cfg.units).map(([k, v]) => [cfg.foldUnitCase ? k.toLowerCase() : k, v]));
  for (const r of readings) {
    const key = `${r.marker}|${r.unit}`;
    const factor = factors.get(cfg.foldUnitCase ? key.toLowerCase() : key);
    let value: number;
    if (factor !== undefined) value = r.value * factor;
    else if (cfg.ifccHbA1c && r.marker === 'HbA1c' && r.unit === 'mmol/mol') value = r.value / 10.929 + 2.15;
    else { rejected.push(r); continue; }
    value = Math.round(value * 100) / 100;
    const [lo, hi] = cfg.ranges[r.marker];
    const flag: Flag = value < lo ? 'low' : value > hi ? 'high' : 'in range';
    const id = cfg.duplicates === 'keep-all' ? `${r.sample}|${r.marker}|${r.upload}` : `${r.sample}|${r.marker}`;
    if (cfg.duplicates === 'keep-first' && kept.has(id)) continue;
    kept.set(id, { sample: r.sample, marker: r.marker, value, flag });
  }
  return { results: [...kept.values()], rejected };
}

const SPREAD: Record<Marker, [number, number, string]> = {
  'hs-CRP': [0.2, 4.5, 'mg/L'], Testosterone: [220, 980, 'ng/dL'], HbA1c: [4.6, 6.2, '%'], ApoB: [55, 125, 'mg/dL'],
};

export function batch(seed: number, size: number, extras: Reading[] = []): Reading[] {
  let s = seed;
  const rnd = () => (s = (s * 48271) % 2147483647) / 2147483647;
  const markers = Object.keys(SPREAD) as Marker[];
  const out: Reading[] = [];
  for (let i = 0; i < size; i++) {
    const marker = markers[i % markers.length]!;
    const [lo, hi, unit] = SPREAD[marker];
    out.push({ sample: `S-${seed}-${i + 1}`, marker, unit, upload: 1, value: Math.round((lo + rnd() * (hi - lo)) * 100) / 100 });
  }
  return [...out, ...extras];
}

export interface Change { sample: string; marker: Marker; before: string; after: string }

export function compare(before: Config, after: Config, readings: Reading[]) {
  const a = run(before, readings), b = run(after, readings);
  const show = (rs: Result[]) => {
    const m = new Map<string, string[]>();
    for (const r of rs) {
      const k = `${r.sample}|${r.marker}`;
      m.set(k, [...(m.get(k) ?? []), `${r.value} ${r.flag}`]);
    }
    return m;
  };
  const x = show(a.results), y = show(b.results);
  const changed: Change[] = [];
  for (const k of new Set([...x.keys(), ...y.keys()])) {
    const l = x.get(k)?.join(', ') ?? 'not reported', r = y.get(k)?.join(', ') ?? 'not reported';
    const [sample, marker] = k.split('|') as [string, Marker];
    if (l !== r) changed.push({ sample, marker, before: l, after: r });
  }
  const flagged = (rs: Result[]) => (rs.length ? rs.filter(r => r.flag !== 'in range').length / rs.length : 0);
  return {
    changed,
    rejectedBefore: a.rejected.length,
    rejectedAfter: b.rejected.length,
    rejectRate: readings.length ? b.rejected.length / readings.length : 0,
    flagRateBefore: flagged(a.results),
    flagRateAfter: flagged(b.results),
    rejected: b.rejected,
  };
}
