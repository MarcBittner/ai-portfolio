import type { Result } from "./types";

export function Waiting({ r }: { r: Result }) {
  const most = Math.max(1, ...r.steps.flatMap((s) => s.waiting));
  const labels = r.label_hours.reduce((a, b) => a + b, 0);
  return (
    <section>
      <h2>Where attack scenarios wait</h2>
      <p className="hint">
        Scenarios left waiting before each step at the end of the week. An underlined number means every hour of that step was used, so the step is the limit.
        {labels > 0 && ` ${Math.round(labels)} reviewer hours go into proving the grader.`}
      </p>
      <div className="scroll">
        <table className="heat">
          <thead><tr><th>Step</th>{r.engineers.map((_, w) => <th key={w}>W{w + 1}</th>)}</tr></thead>
          <tbody>
            {r.steps.map((s) => (
              <tr key={s.id}>
                <th>{s.name}<small>{s.who}</small></th>
                {s.waiting.map((n, w) => {
                  const share = n / most;
                  const full = s.used[w] >= s.hours[w] - 0.15 && s.hours[w] > 0;
                  return (
                    <td key={w} title={`${s.used[w]} of ${s.hours[w]} hours used`} className={full ? "full" : ""}
                      style={{ background: n >= 0.5 ? `rgb(${255 - 215 * share} ${250 - 160 * share} ${248 - 140 * share})` : undefined, color: share > 0.55 ? "#fff" : undefined }}>
                      {n >= 0.5 ? Math.round(n) : ""}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
