export function Sparkline({ values, tone = "ok" }: { values: number[]; tone?: "ok" | "alert" }) {
  const lo = Math.min(...values);
  const span = Math.max(...values) - lo || 1;
  const pts = values
    .map((v, i) => `${((i * 100) / Math.max(values.length - 1, 1)).toFixed(1)},${(22 - ((v - lo) * 20) / span).toFixed(1)}`)
    .join(" ");
  return (
    <svg viewBox="0 0 100 24" className={`spark spark-${tone}`} aria-hidden="true">
      <polyline points={pts} fill="none" />
    </svg>
  );
}
