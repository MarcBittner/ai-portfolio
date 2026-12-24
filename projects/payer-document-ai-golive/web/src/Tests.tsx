import { useEffect, useState } from "react";
import { call, type State, type TestRun } from "./api";
import type { Act } from "./App";

export default function Tests({ state, act }: { state: State; act: Act }) {
  const [version, setVersion] = useState("v2");
  const [run, setRun] = useState<TestRun | null>(null);

  useEffect(() => {
    call<TestRun>(`/api/tests/${version}`).then(setRun);
  }, [version, state]);

  return (
    <>
      <h2>Check a change before it goes live</h2>
      <p>The test set is the queue's known answers plus every reviewer correction. In use: rules {state.version}.</p>
      <label>Version to test
        <select value={version} onChange={(e) => setVersion(e.target.value)}>
          {["v1", "v2", "v3"].map((v) => <option key={v} value={v}>rules {v}</option>)}
        </select>
      </label>
      {run && (
        <>
          <p>{run.candidate.note}</p>
          <p><strong>{run.candidate.accuracy}%</strong> of fields right, against {run.current.accuracy}% in use.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Field</th><th>In use ({run.current.version})</th><th>Tested ({run.candidate.version})</th></tr></thead>
              <tbody>
                {Object.entries(run.candidate.fields).map(([f, v]) => (
                  <tr key={f}>
                    <td>{f}</td>
                    <td>{run.current.fields[f]}%</td>
                    <td className={v < run.current.fields[f] ? "bad" : ""}>{v}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {run.blocked.length > 0
            ? <ul className="bad">{run.blocked.map((b) => <li key={b}>{b}</li>)}</ul>
            : <p className="good">Passes the release check.</p>}
          <button disabled={version === state.version} onClick={() => act(`/api/release/${version}`)}>Release rules {version}</button>
          {run.candidate.misses.length > 0 && (
            <>
              <h3>Misses</h3>
              <div className="scroll">
                <table>
                  <thead><tr><th>Request</th><th>Field</th><th>Read</th><th>Expected</th></tr></thead>
                  <tbody>
                    {run.candidate.misses.map((m) => (
                      <tr key={m.doc + m.field}>
                        <td>{m.doc}</td><td>{m.field}</td><td>{m.read || "nothing"}</td><td>{m.expected}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
