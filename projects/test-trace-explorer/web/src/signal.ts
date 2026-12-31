export interface Channel {
  id: string;
  name: string;
  unit: string;
  dt: number;
  values: Float32Array;
  levels?: Level[];
}
interface Level {
  size: number;
  min: Float32Array;
  max: Float32Array;
}

const FAN = 8;

export function levelsOf(c: Channel): Level[] {
  if (c.levels) return c.levels;
  const levels: Level[] = [];
  let min = c.values, max = c.values, size = 1;
  while (min.length > FAN) {
    const n = Math.ceil(min.length / FAN);
    const lo = new Float32Array(n).fill(Infinity), hi = new Float32Array(n).fill(-Infinity);
    for (let i = 0; i < min.length; i++) {
      const b = (i / FAN) | 0;
      if (min[i] < lo[b]) lo[b] = min[i];
      if (max[i] > hi[b]) hi[b] = max[i];
    }
    size *= FAN;
    levels.push({ size, min: lo, max: hi });
    min = lo;
    max = hi;
  }
  return (c.levels = levels);
}

/** Exact min and max of samples [from, to), read from the coarsest blocks that fit. */
export function range(c: Channel, from: number, to: number): [number, number] {
  const levels = levelsOf(c);
  let lo = Infinity, hi = -Infinity;
  let i = Math.max(0, from);
  const end = Math.min(c.values.length, to);
  while (i < end) {
    let k = levels.length - 1;
    while (k >= 0 && (i % levels[k].size !== 0 || i + levels[k].size > end)) k--;
    if (k < 0) {
      const v = c.values[i++];
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    } else {
      const b = i / levels[k].size;
      if (levels[k].min[b] < lo) lo = levels[k].min[b];
      if (levels[k].max[b] > hi) hi = levels[k].max[b];
      i += levels[k].size;
    }
  }
  return [lo, hi];
}

export interface Column {
  x: number;
  min: number;
  max: number;
}

/** One min/max pair per pixel column, so a one-sample spike is never dropped. */
export function envelope(c: Channel, t0: number, t1: number, width: number, shift = 0): Column[] {
  const out: Column[] = [];
  const a = (t0 - shift) / c.dt, b = (t1 - shift) / c.dt, per = (b - a) / width;
  if (per <= 1) {
    for (let i = Math.max(0, Math.floor(a)); i <= Math.min(c.values.length - 1, Math.ceil(b)); i++)
      out.push({ x: (i - a) / per, min: c.values[i], max: c.values[i] });
    return out;
  }
  for (let x = 0; x < width; x++) {
    const from = Math.floor(a + x * per), to = Math.floor(a + (x + 1) * per);
    if (to <= 0 || from >= c.values.length) continue;
    const [min, max] = range(c, from, to);
    out.push({ x, min, max });
  }
  return out;
}

export function valueAt(c: Channel, t: number, shift = 0): number | undefined {
  return c.values[Math.round((t - shift) / c.dt)];
}

export interface Difference {
  id: string;
  name: string;
  peak: number;
  unit: string;
  first: number;
  score: number;
}

/** Channels ranked by how far this run leaves the other one, as a share of the channel's span. */
export function differences(run: Channel[], other: Channel[], shift: number, threshold = 0.08): Difference[] {
  const out: Difference[] = [];
  for (const c of run) {
    const o = other.find((x) => x.id === c.id);
    if (!o) continue;
    const [lo, hi] = range(o, 0, o.values.length);
    const span = hi - lo || 1;
    let peak = 0, first = -1;
    for (let i = 0; i < c.values.length; i++) {
      const v = valueAt(o, i * c.dt, shift);
      if (v === undefined) continue;
      const d = Math.abs(c.values[i] - v);
      if (d > peak) peak = d;
      if (first < 0 && d > threshold * span) first = i * c.dt;
    }
    if (first >= 0) out.push({ id: c.id, name: c.name, unit: c.unit, peak, first, score: peak / span });
  }
  return out.sort((a, b) => a.first - b.first);
}

/** The channel farthest from the sample-by-sample median of the group. */
export function oddOneOut(group: Channel[]): { channel: Channel; at: number } {
  const n = group[0].values.length, step = Math.max(1, Math.floor(n / 300));
  let best = group[0], worst = -1, at = 0;
  const column = new Float32Array(group.length);
  for (let i = 0; i < n; i += step) {
    for (let k = 0; k < group.length; k++) column[k] = group[k].values[i];
    const mid = column.slice().sort()[group.length >> 1];
    for (let k = 0; k < group.length; k++) {
      const d = Math.abs(group[k].values[i] - mid);
      if (d > worst) {
        worst = d;
        best = group[k];
        at = i * group[k].dt;
      }
    }
  }
  return { channel: best, at };
}

const UNITS: [number, string][] = [
  [31_557_600, "y"], [86_400, "d"], [3600, "h"], [60, "min"], [1, "s"], [1e-3, "ms"], [1e-6, "µs"], [1e-9, "ns"],
];

export function timeUnit(span: number): [number, string] {
  return UNITS.find(([size]) => span >= size * 3) ?? UNITS[UNITS.length - 1];
}

export function formatTime(t: number, span: number): string {
  const [size, unit] = timeUnit(span);
  const digits = Math.max(0, Math.min(6, Math.ceil(-Math.log10(span / size / 200))));
  return `${(t / size).toFixed(digits)} ${unit}`;
}
