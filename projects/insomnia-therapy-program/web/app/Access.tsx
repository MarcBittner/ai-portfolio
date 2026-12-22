"use client";

import { useEffect, useState } from "react";
import { gql, Health } from "../lib/api";

export default function Access() {
  const [data, setData] = useState<Health["accessHealth"] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    gql<Health>("AccessHealth")
      .then((d) => setData(d.accessHealth))
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p>Loading…</p>;
  const meets = data.successPercent === null || data.successPercent >= data.targetPercent;

  return (
    <section>
      <h2>Can patients use the program?</h2>
      <p className="big">
        {data.successPercent === null ? "No traffic yet." : `${data.successPercent}% of requests succeeded.`}
      </p>
      <p className={meets ? "done" : "flag"}>
        Target {data.targetPercent}%. {meets ? "Within target." : "Below target: patients are being blocked."}
      </p>
      <p className="note">
        Measured from real requests to this demo. A rejected entry (the patient typed something impossible) is counted apart
        from a failure (the service broke). No health data is recorded here.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Operation</th>
              <th>Calls</th>
              <th>Rejected</th>
              <th>Failed</th>
              <th>95th percentile</th>
            </tr>
          </thead>
          <tbody>
            {data.operations.map((o) => (
              <tr key={o.name}>
                <td>{o.name}</td>
                <td>{o.calls}</td>
                <td>{o.rejected}</td>
                <td>{o.errors}</td>
                <td>{o.p95Ms} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
