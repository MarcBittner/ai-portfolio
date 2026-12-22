import { useState } from "react";
import { releasePlan } from "./core/release";

export function Release() {
  const [minimum, setMinimum] = useState(80);
  const rows = releasePlan(minimum);
  const ready = rows.filter((r) => r.ready).length;
  return (
    <section className="card wide" aria-labelledby="release-h">
      <h2 id="release-h">3. What can the squad ship?</h2>
      <div className="controls">
        <label>
          Readers who must be covered
          <select value={minimum} onChange={(e) => setMinimum(Number(e.target.value))}>
            {[60, 80, 95].map((n) => <option key={n} value={n}>{n}% on each platform</option>)}
          </select>
        </label>
        <p aria-live="polite"><strong>{ready} of {rows.length}</strong> ready to ship</p>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Feature</th><th>iOS</th><th>Android</th><th>Status</th><th>Owner</th><th>Next step</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <th scope="row">{r.name}</th>
                <td>{r.coverage.iOS}%</td>
                <td>{r.coverage.Android}%</td>
                <td><span className={r.ready ? "tag ok" : "tag wait"}>{r.ready ? "Ready" : "Blocked"}</span></td>
                <td>{r.owner}</td>
                <td>{r.next}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
