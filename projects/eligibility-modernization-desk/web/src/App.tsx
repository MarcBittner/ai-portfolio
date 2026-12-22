import { useEffect, useState } from "react";
import { call, type State } from "./api";
import Differences from "./Differences";
import Enroll from "./Enroll";
import { cutoverStatus } from "./words";

export type Send = (path: string, body: unknown) => Promise<boolean>;

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState("");

  const send: Send = async (path, body) => {
    try {
      setState(await call(path, body));
      setError("");
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  };

  useEffect(() => {
    const load = () => call("/api/state").then(setState, (e: Error) => setError(e.message));
    load();
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, []);

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header>
        <h1>Veteran eligibility and enrollment modernization</h1>
        <p>
          Move health care eligibility decisions out of the legacy monolith into a Spring Boot service
          without changing any veteran's priority group by accident. Sample data is invented and the rules are simplified.
        </p>
        <p className="links">
          <a href="/swagger-ui/index.html">REST API (Swagger)</a>
          <button type="button" className="quiet" onClick={() => send("/api/reset", {})}>Reset sample data</button>
        </p>
      </header>
      <main id="main">
        <div role="alert">{error && <p className="error">{error}</p>}</div>
        {!state ? <p>Loading applications...</p> : (
          <>
            <section aria-labelledby="h-cut" className="card">
              <h2 id="h-cut">Cutover</h2>
              <dl className="stats">
                <div><dt>Applications replayed</dt><dd>{state.total}</dd></div>
                <div><dt>Same result in both</dt><dd>{state.matching}</dd></div>
                <div><dt>Open differences</dt><dd>{state.open}</dd></div>
                <div><dt>Live decisions</dt><dd>{state.routedToNew ? "New service" : "Legacy engine"}</dd></div>
              </dl>
              <p role="status">{cutoverStatus(state)}</p>
              {state.routedToNew
                ? <button type="button" onClick={() => send("/api/routing", { newService: false })}>Roll back to legacy</button>
                : <button type="button" onClick={() => send("/api/routing", { newService: true })}>Route decisions to new service</button>}
            </section>
            <Differences items={state.differences} send={send} />
            <Enroll state={state} send={send} />
            <section aria-labelledby="h-rows" className="card">
              <h2 id="h-rows">Every application, both engines</h2>
              <div className="scroll" tabIndex={0} role="region" aria-labelledby="h-rows">
                <table>
                  <thead>
                    <tr><th>Applicant</th><th>Legacy (SOAP)</th><th>New service (REST)</th><th>Reason from new service</th><th>Result</th></tr>
                  </thead>
                  <tbody>
                    {state.rows.map((r) => (
                      <tr key={r.id} className={r.area ? "differs" : ""}>
                        <th scope="row">{r.name}</th><td>{r.legacy}</td><td>{r.modern}</td><td>{r.modernReason}</td>
                        <td>{r.area ? "Differs" : "Same"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </main>
    </>
  );
}
