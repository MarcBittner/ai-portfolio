import { average, change, peak, total } from "./math";
import type { Series } from "./types";

function Arrow({ percent }: { percent: number }) {
  if (percent === 0) return <span>no change</span>;
  return (
    <span className={percent > 0 ? "up" : "down"}>
      {percent > 0 ? "up" : "down"} {Math.abs(percent).toFixed(0)}%
    </span>
  );
}

export function SummaryRow({ series }: { series: Series[] }) {
  return (
    <table>
      <thead>
        <tr>
          <th>Metric</th>
          <th>Total</th>
          <th>Average</th>
          <th>Best day</th>
          <th>Trend</th>
        </tr>
      </thead>
      <tbody>
        {series.map((item) => (
          <tr key={item.name}>
            <td>{item.name}</td>
            <td>{total(item.points)}</td>
            <td>{average(item.points).toFixed(1)}</td>
            <td>{peak(item.points)?.label ?? "none"}</td>
            <td>
              <Arrow percent={change(item.points)} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
