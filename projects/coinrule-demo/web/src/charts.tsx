import { useEffect, useState } from 'react';
import { api } from './api';
import type { AssetId } from './types';

export type Line = { name: string; color: string; values: number[] };

export function LineChart({ lines, label, markers, cursor }: { lines: Line[]; label: string; markers?: { x: number; text: string }[]; cursor?: number }) {
  const W = 640;
  const H = 180;
  const P = 34;
  const all = lines.flatMap((l) => l.values);
  const n = Math.max(1, ...lines.map((l) => l.values.length));
  if (!all.length) return <div className="chart-empty">no data</div>;
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const span = hi - lo || 1;
  const x = (i: number) => P + (i / Math.max(1, n - 1)) * (W - P - 8);
  const y = (v: number) => H - 18 - ((v - lo) / span) * (H - 30);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={label}>
      <text x={4} y={16} className="axis">{hi.toFixed(2)}</text>
      <text x={4} y={H - 20} className="axis">{lo.toFixed(2)}</text>
      {lines.map((l) => (
        <polyline key={l.name} fill="none" stroke={l.color} strokeWidth={1.8} points={l.values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')} />
      ))}
      {cursor !== undefined && <line x1={x(cursor)} x2={x(cursor)} y1={6} y2={H - 16} className="cursor-line" />}
      {markers?.map((m, k) => (
        <circle key={k} cx={x(m.x)} cy={y(lines[0]!.values[m.x] ?? lo)} r={4} className="marker"><title>{m.text}</title></circle>
      ))}
      <text x={P} y={H - 3} className="axis">candle 0</text>
      <text x={W - 70} y={H - 3} className="axis">candle {n - 1}</text>
    </svg>
  );
}

const cache = new Map<AssetId, number[]>();

export function usePrices(asset: AssetId): number[] {
  const [v, setV] = useState<number[]>(cache.get(asset) ?? []);
  useEffect(() => {
    const hit = cache.get(asset);
    if (hit) {
      setV(hit);
      return;
    }
    let live = true;
    void api<{ candles: { c: number }[] }>('GET', `/candles/${asset}`).then((r) => {
      const prices = r.candles.map((c) => c.c);
      cache.set(asset, prices);
      if (live) setV(prices);
    });
    return () => {
      live = false;
    };
  }, [asset]);
  return v;
}
