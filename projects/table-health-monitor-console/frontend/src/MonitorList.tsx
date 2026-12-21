import { fmt } from "./api";
import { Sparkline } from "./components/Sparkline";
import { StatusBadge } from "./components/StatusBadge";
import type { FeedbackSummary, Monitor } from "./types";

interface Props {
  monitors: Monitor[];
  feedback: FeedbackSummary;
  onOpen: (table: string, metric: string) => void;
  onReset: () => void;
}

export function MonitorList({ monitors, feedback, onOpen, onReset }: Props) {
  const tables = [...new Set(monitors.map((m) => m.table))];
  return (
    <main>
      <section className="intro">
        <h2>Which of your tables need a look today?</h2>
        <p>
          Each monitor learns what normal looks like for its metric, including the weekend dip, and flags days outside
          that band. Open one with an alert, see which segment moved, and tell the monitor whether the alert was
          expected. Tables and numbers are invented.
        </p>
      </section>
      {feedback.hint && <p className="hint" role="status">{feedback.hint}</p>}
      {tables.map((t) => (
        <section key={t} className="card">
          <h3>{t}</h3>
          <table className="grid">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Last 4 weeks</th>
                <th>Latest</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {monitors
                .filter((m) => m.table === t)
                .map((m) => (
                  <tr key={m.metric} className="row" onClick={() => onOpen(m.table, m.metric)}>
                    <td>
                      <button className="link" onClick={() => onOpen(m.table, m.metric)}>
                        {m.metric}
                      </button>
                    </td>
                    <td>
                      <Sparkline values={m.spark} tone={m.status === "alert" ? "alert" : "ok"} />
                    </td>
                    <td>
                      {fmt(m.latest)} {m.unit}
                    </td>
                    <td>
                      {m.status === "alert" ? (
                        <StatusBadge tone="alert">{`${m.open} to review`}</StatusBadge>
                      ) : (
                        <StatusBadge tone="ok">healthy</StatusBadge>
                      )}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </section>
      ))}
      <p className="foot">
        Reviewed so far: {feedback.expected} expected, {feedback.issue} real issues.{" "}
        <button className="link" onClick={onReset}>Start over</button>
      </p>
    </main>
  );
}
