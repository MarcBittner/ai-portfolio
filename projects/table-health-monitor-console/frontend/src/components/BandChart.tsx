import type { Anomaly } from "../types";

interface Props {
  values: number[];
  lower: number[];
  upper: number[];
  anomalies: Anomaly[];
  selected?: string;
  onSelect?: (a: Anomaly) => void;
  height?: number;
  label: string;
}

const W = 640;
const PAD = 8;

export function BandChart({ values, lower, upper, anomalies, selected, onSelect, height = 180, label }: Props) {
  const lo = Math.min(...values, ...lower);
  const hi = Math.max(...values, ...upper);
  const span = hi - lo || 1;
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / Math.max(values.length - 1, 1);
  const y = (v: number) => height - PAD - ((v - lo) * (height - 2 * PAD)) / span;
  const line = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const bandPath =
    upper.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("") +
    [...lower].reverse().map((v, k) => `L${x(lower.length - 1 - k).toFixed(1)},${y(v).toFixed(1)}`).join("") +
    "Z";
  return (
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label} className="chart">
      <path d={bandPath} className="chart-band" />
      <path d={line} className="chart-line" />
      {anomalies.map((a) => (
        <circle
          key={a.id}
          cx={x(a.day)}
          cy={y(a.value)}
          r={a.id === selected ? 7 : 5}
          className={`chart-dot${a.verdict ? " reviewed" : ""}${a.id === selected ? " chosen" : ""}`}
          tabIndex={0}
          role="button"
          aria-label={`Anomaly on ${a.date}`}
          onClick={() => onSelect?.(a)}
          onKeyDown={(e) => e.key === "Enter" && onSelect?.(a)}
        />
      ))}
    </svg>
  );
}
