import { useEffect, useState } from "react";
import { differs, HOPS, money, ownCheckNote, totals, type Overview, type Stress, type Trace } from "./model";

async function get<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`The server answered ${r.status}. Try again.`);
  return r.json();
}

export default function App() {
  const [on, setOn] = useState<string[]>([]);
  const [picked, setPicked] = useState("G-102");
  const [books, setBooks] = useState<Overview>();
  const [trace, setTrace] = useState<Trace>();
  const [stress, setStress] = useState<Stress>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fixes = on.join(",");

  useEffect(() => {
    let live = true;
    setStress(undefined);
    Promise.all([get<Overview>(`/api/books?fixes=${fixes}`), get<Trace>(`/api/grants/${picked}?fixes=${fixes}`)])
      .then(([b, t]) => { if (live) { setBooks(b); setTrace(t); setError(""); } })
      .catch((e) => live && setError(e.message));
    return () => { live = false; };
  }, [fixes, picked]);

  const toggle = (key: string) => setOn((v) => (v.includes(key) ? v.filter((k) => k !== key) : [...v, key]));

  const runStress = () => {
    setBusy(true);
    get<Stress>(`/api/stress?fixes=${fixes}`).then(setStress).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };

  if (!books || !trace) return <main><p>{error || "Loading the books..."}</p></main>;

  const sums = totals(books.grants);
  const wrong = books.grants.filter((g) => g.brokenAt).length;

  return (
    <main>
      <header>
        <h1>Why don't the grant payments add up?</h1>
        <p>
          A foundation's FY{books.fiscalYear} grants pass through four services: awards, payment schedules, finance and
          board reporting. {ownCheckNote(books.ownChecks)} This traces every grant across them and names the boundary
          where the money changed. All data is invented.
        </p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section aria-label="Totals by service" className="totals">
        {sums.map((s, i) => (
          <div key={s.key} className={i > 0 && s.cents !== sums[i - 1].cents ? "total off" : "total"}>
            <span>{s.label}</span>
            <strong>{money(s.cents)}</strong>
            <small>{s.service}</small>
          </div>
        ))}
      </section>
      <p className={wrong ? "verdict bad" : "verdict good"} role="status">
        {wrong ? `${wrong} of ${books.grants.length} grants do not reconcile.` : `All ${books.grants.length} grants reconcile.`}
      </p>

      <section>
        <h2>Grants</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Grant</th>{HOPS.map((h) => <th key={h.key} className="num">{h.label}</th>)}<th>Breaks at</th></tr>
            </thead>
            <tbody>
              {books.grants.map((g) => (
                <tr key={g.id} className={g.id === picked ? "picked" : ""}>
                  <td><button className="link" onClick={() => setPicked(g.id)} aria-pressed={g.id === picked}>{g.id} {g.name}</button></td>
                  {HOPS.map((h, i) => <td key={h.key} className={differs(g, i) ? "num off" : "num"}>{money(g[h.key])}</td>)}
                  <td>{g.brokenAt ?? "Reconciled"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Trace: {trace.grant.id} {trace.grant.name}</h2>
        <ol className="hops">
          {HOPS.map((h, i) => (
            <li key={h.key} className={differs(trace.grant, i) ? "off" : ""}>
              <small>{h.service}</small>
              <strong>{money(trace.grant[h.key])}</strong>
              {differs(trace.grant, i) && <em>changed here</em>}
            </li>
          ))}
        </ol>
        {trace.causes.length === 0 ? <p className="verdict good">The same amount arrived at all four services.</p>
          : trace.causes.map((c) => <p key={c.text} className="cause">{c.text}</p>)}
        <details>
          <summary>Messages for this grant ({trace.log.length})</summary>
          <ul className="log">{trace.log.map((l, i) => <li key={i}><b>{l.service}</b> {l.text}</li>)}</ul>
        </details>
      </section>

      <section>
        <h2>Fix it at the boundary</h2>
        <p>Tick a decision and the whole pipeline replays with it.</p>
        <div className="fixes">
          {books.fixes.map((f) => (
            <article key={f.key} className={trace.causes.some((c) => c.fix === f.key) ? "wanted" : ""}>
              <label>
                <input type="checkbox" checked={on.includes(f.key)} onChange={() => toggle(f.key)} />
                <span>{f.title}</span>
              </label>
              <small>{f.boundary}</small>
              <details>
                <summary>Decision record</summary>
                <p><b>Decision.</b> {f.decision}</p>
                <p><b>Why.</b> {f.why}</p>
                <p><b>Cost.</b> {f.cost}</p>
              </details>
            </article>
          ))}
        </div>
      </section>

      <section>
        <h2>Does it hold under messy delivery?</h2>
        <p>Replays the year 200 times. Award messages arrive out of order and any message may arrive twice.</p>
        <button onClick={runStress} disabled={busy}>{busy ? "Replaying..." : "Run 200 replays"}</button>
        {stress && (
          <p className={stress.matched === stress.runs ? "verdict good" : "verdict bad"} role="status">
            {stress.matched} of {stress.runs} replays reconciled.
            {stress.firstFailedRun !== null && ` Replay ${stress.firstFailedRun} left ${stress.firstFailedGrants.join(", ")} wrong.`}
          </p>
        )}
      </section>

      <section>
        <h2>What three services check on their own</h2>
        <ul className="checks">
          {books.ownChecks.map((c) => (
            <li key={c.service}><b>{c.service}: {c.passed ? "passes" : "fails"}</b> {c.rule}</li>
          ))}
        </ul>
        <details>
          <summary>The cross-service query</summary>
          <pre>{books.sql}</pre>
        </details>
      </section>
    </main>
  );
}
