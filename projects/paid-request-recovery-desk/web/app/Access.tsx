import { useEffect, useState } from "react";
import { call, Refused } from "../lib/api";
import type { Logins, View } from "../lib/types";
import type { Act } from "./page";

export function Access({ view, act, busy }: { view: View; act: Act; busy: boolean }) {
  const [result, setResult] = useState<Logins | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setResult(null); setError(""); }, [view]);
  const run = async () => {
    try {
      setResult(await call<Logins>("/api/logins", { tables: view.tables, settings: view.settings }));
    } catch (e) {
      setError(e instanceof Refused ? e.message : "The test failed.");
    }
  };
  return (
    <section>
      <h2>Can each client open only their own projects?</h2>
      <p>
        This runs the client portal&apos;s project query once per client. Each project that opens is compared with the login that sent
        the request. The query can be right and still show the wrong file, when the project itself was filed under the wrong client.
      </p>
      <button className="main" onClick={run} disabled={busy}>Try every client login</button>
      {error && <p className="error">{error}</p>}
      {result && (
        <>
          <p role="status" className={result.leaks.length ? "stop" : "fine"}>
            {result.logins} logins opened {result.opened} projects. {result.leaks.length === 0
              ? "No project opened for a client who did not ask for it."
              : `${result.leaks.length} opened for the wrong client.`}
          </p>
          {result.leaks.map((l) => (
            <p key={l.project_id}><b>{l.opened_by}</b> can open <b>{l.project_id}</b>, which <b>{l.belongs_to}</b> asked for ({l.request_id}). Open to them since {l.since}.</p>
          ))}
          {result.leaks.length > 0 && !view.open_question && (
            <p>
              <button disabled={busy} onClick={() => act("/api/repair", { project_system: "answers" })}>Run the safe repairs ({view.report.summary.safe})</button>
              {" "}moves it back, then try the logins again.
            </p>
          )}
          {result.no_request.length > 0 && (
            <p className="small">Made by hand and tied to no request, so their owner cannot be checked: {result.no_request.join(", ")}.</p>
          )}
          <div className="scroll">
            <table>
              <thead><tr><th>Client</th><th>Projects that open</th><th>Of these, not theirs</th></tr></thead>
              <tbody>
                {result.clients.map((c) => <tr key={c.client} className={c.wrong ? "unknown" : ""}><td>{c.client}</td><td>{c.opens}</td><td>{c.wrong}</td></tr>)}
              </tbody>
            </table>
          </div>
          <pre className="scroll">{result.query}</pre>
        </>
      )}
    </section>
  );
}
