import { movingAverage, peak } from "./math";
import type { Point, Series } from "./types";

const WIDTH = 420;
const HEIGHT = 160;

function toPath(points: Point[], highest: number): string {
  const step = WIDTH / Math.max(1, points.length - 1);
  return points
    .map((point, index) => {
      const x = index * step;
      const y = HEIGHT - (point.value / highest) * HEIGHT;
      return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

export function LineChart({ series }: { series: Series }) {
  const highest = peak(series.points)?.value || 1;
  const smooth = movingAverage(series.points, 3);

  return (
    <figure>
      <figcaption>{series.name}, with three day average</figcaption>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT + 20}`} role="img" aria-label={series.name}>
        <path d={toPath(series.points, highest)} stroke={series.color} fill="none" strokeWidth={2} />
        <path d={toPath(smooth, highest)} stroke={series.color} fill="none" strokeDasharray="4 4" opacity={0.6} />
        {series.points.map((point, index) => (
          <text
            key={point.label}
            x={(index * WIDTH) / Math.max(1, series.points.length - 1)}
            y={HEIGHT + 14}
            textAnchor="middle"
            fontSize={11}
          >
            {point.label}
          </text>
        ))}
      </svg>
    </figure>
  );
}
