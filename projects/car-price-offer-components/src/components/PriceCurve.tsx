import type { Bin } from "../shared/types";
import { money } from "../shared/types";

export interface Marker { label: string; price: number; color: string }

export function PriceCurve({ bins, markers, sales }: { bins: Bin[]; markers: Marker[]; sales: number }) {
  if (!sales) return <p className="empty">No local sales to chart yet.</p>;
  const prices = [bins[0].from, bins[bins.length - 1].to, ...markers.map((m) => m.price)];
  const low = Math.min(...prices);
  const high = Math.max(...prices);
  const x = (p: number) => ((p - low) / (high - low)) * 600;
  const top = Math.max(...bins.map((b) => b.count));
  return (
    <figure className="curve">
      <svg viewBox="0 0 600 160" role="img" aria-label={`Prices paid in ${sales} local sales`} preserveAspectRatio="none">
        {bins.map((b) => (
          <rect key={b.from} x={x(b.from) + 1} width={Math.max(1, x(b.to) - x(b.from) - 2)} y={150 - (b.count / top) * 140} height={(b.count / top) * 140} className="bar" />
        ))}
        {markers.map((m) => (
          <line key={m.label} x1={x(m.price)} x2={x(m.price)} y1={0} y2={150} stroke={m.color} strokeWidth={3} vectorEffect="non-scaling-stroke" />
        ))}
      </svg>
      <div className="axis"><span>{money(low)}</span><span>{money(high)}</span></div>
      <figcaption>
        {markers.map((m) => (
          <span key={m.label} className="key"><i style={{ background: m.color }} />{m.label} {money(m.price)}</span>
        ))}
      </figcaption>
    </figure>
  );
}
