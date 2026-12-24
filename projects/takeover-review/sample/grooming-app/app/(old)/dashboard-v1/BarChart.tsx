import { peak } from "./math";
import type { Series } from "./types";

const WIDTH = 420;
const HEIGHT = 160;
const GAP = 8;

export function BarChart({ series }: { series: Series }) {
  const highest = peak(series.points)?.value || 1;
  const barWidth = WIDTH / series.points.length - GAP;

  return (
    <figure>
      <figcaption>{series.name}</figcaption>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT + 20}`} role="img" aria-label={series.name}>
        {series.points.map((point, index) => {
          const height = (point.value / highest) * HEIGHT;
          const x = index * (barWidth + GAP);
          return (
            <g key={point.label}>
              <rect x={x} y={HEIGHT - height} width={barWidth} height={height} fill={series.color} rx={3} />
              <text x={x + barWidth / 2} y={HEIGHT + 14} textAnchor="middle" fontSize={11}>
                {point.label}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}
