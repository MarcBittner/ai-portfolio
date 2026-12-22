"use client";

import { useEffect, useState } from "react";
import { gql, Outcomes } from "../lib/api";
import { percent, signed } from "../lib/format";

export default function CareTeam() {
  const [data, setData] = useState<Outcomes | null>(null);
  const [onlyFlagged, setOnlyFlagged] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    gql<Outcomes>("Outcomes")
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p>Loading outcomes…</p>;

  const measured = data.outcomes.filter((r) => r.status !== "Too early");
  const better = measured.filter((r) => r.status === "Responded" || r.status === "Remission");
  const flagged = data.outcomes.filter((r) => r.flags.length);
  const rows = onlyFlagged ? flagged : data.outcomes;

  return (
    <>
      <dl className="stats">
        <div>
          <dt>Enrolled</dt>
          <dd>{data.outcomes.length}</dd>
        </div>
        <div>
          <dt>Improved or in remission</dt>
          <dd>{percent(better.length, measured.length)}%</dd>
        </div>
        <div>
          <dt>Need follow-up</dt>
          <dd>{flagged.length}</dd>
        </div>
      </dl>
      <section>
        <h2>Partner outcome report</h2>
        <p className="note">
          Aggregates only. A group with fewer than 5 measured patients is withheld so nobody can be picked out.{" "}
          <a href="/partner-report.csv">Download CSV</a>
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Partner</th>
                <th>Enrolled</th>
                <th>Measured</th>
                <th>Mean change in severity</th>
                <th>Responded</th>
                <th>Remission</th>
              </tr>
            </thead>
            <tbody>
              {data.partnerReport.map((l) => (
                <tr key={l.sponsor}>
                  <td>{l.sponsor}</td>
                  <td>{l.enrolled}</td>
                  <td>{l.measured}</td>
                  {l.suppressed ? (
                    <td colSpan={3}>Withheld: group too small</td>
                  ) : (
                    <>
                      <td>{signed(l.meanChange!)}</td>
                      <td>{l.responderPercent}%</td>
                      <td>{l.remissionPercent}%</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Care team list</h2>
        <label className="check">
          <input type="checkbox" checked={onlyFlagged} onChange={(e) => setOnlyFlagged(e.target.checked)} />
          Show only patients who need follow-up
        </label>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Patient</th>
                <th>Week</th>
                <th>Severity, first to latest</th>
                <th>Outcome</th>
                <th>Nights logged, last 7</th>
                <th>Follow-up</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td>
                  <td>{r.week}</td>
                  <td>{r.baseline === null ? "not measured" : `${r.baseline} → ${r.latest}`}</td>
                  <td>{r.status}</td>
                  <td>{r.nightsLogged}</td>
                  <td>
                    {r.flags.map((f) => (
                      <span key={f} className="flag">
                        {f}
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
