import { useEffect, useState } from "react";
import type { PlaceRow, RuleComparison, RuleId } from "../../src/shared/types.js";
import { api } from "./api.js";

export function PlacesStep() {
  const [rule, setRule] = useState<RuleId>("workspace");
  const [data, setData] = useState<{ places: PlaceRow[]; comparison: RuleComparison[] }>();
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    api<{ places: PlaceRow[]; comparison: RuleComparison[] }>(`/api/places?rule=${rule}`).then(
      (d) => live && setData(d),
      (e: Error) => setError(e.message),
    );
    return () => void (live = false);
  }, [rule]);
  const max = Math.max(1, ...(data?.places.map((p) => p.visits) ?? []));
  const shared = data?.comparison[0]?.visits ?? 0;

  return (
    <section id="places" aria-labelledby="places-h">
      <h2 id="places-h">1. Places and foot traffic, last 30 days</h2>
      {error && <p className="error" role="alert">{error}</p>}
      {!data ? (
        <p>Loading visits…</p>
      ) : (
        <>
          <p>The same raw location signals, counted by each tool's own rule. Pick one to see the store table change.</p>
          <div className="rules" role="group" aria-label="Visit definition">
            {data.comparison.map(({ rule: r, visits }) => (
              <button key={r.id} aria-pressed={rule === r.id} onClick={() => setRule(r.id)}>
                <span>{r.tool}</span>
                <strong>{visits.toLocaleString()} visits</strong>
                <small>{r.label}</small>
                <small>{r.id === "workspace" ? "used everywhere below" : `${visits >= shared ? "+" : ""}${Math.round(((visits - shared) / shared) * 100)}% vs shared rule`}</small>
              </button>
            ))}
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Place</th><th>Visits</th><th className="num">Visitors</th><th className="num">Median dwell</th></tr>
              </thead>
              <tbody>
                {data.places.map((p) => (
                  <tr key={p.id} className={p.brand}>
                    <td>{p.name}<small>{p.brand === "yours" ? "your store" : "competitor"}</small></td>
                    <td>
                      <div className="bar" style={{ width: `${(p.visits / max) * 100}%` }} aria-hidden="true" />
                      {p.visits.toLocaleString()}
                    </td>
                    <td className="num">{p.visitors.toLocaleString()}</td>
                    <td className="num">{p.medianDwell} min</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
