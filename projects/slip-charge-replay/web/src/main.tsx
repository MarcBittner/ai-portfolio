import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { COLUMN_NAMES, delta, money } from "./money";
import "./app.css";

type Change = { key: string; title: string; story: string; scope: string; source: string };
type Example = {
  reference: string; marina: string; region: string; currency: string; nights: number;
  diff: Record<string, [number, number]>; allowed: boolean; balanced: boolean;
};
type Result = {
  replayed: number; changed: number; expected: number; unexpected: number; unbalanced: number; passed: boolean;
  totals: { currency: string; columns: { column: string; before: number; after: number }[] }[];
  examples: Example[];
};
type Run = { id: number; change: string; title: string; passed: boolean; shipped_at: string | null; result: Result };
type Note = { text: string; source: string; note: string };

const moved = (t: Result["totals"][number]) => t.columns.some((c) => c.before !== c.after);

async function api<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? `Request failed (${res.status})`);
  return res.json();
}

function App() {
  const [data, setData] = useState<{ bookings: number; marinas: number; changes: Change[] }>();
  const [key, setKey] = useState("one_rounding_helper");
  const [run, setRun] = useState<Run>();
  const [log, setLog] = useState<Run[]>([]);
  const [note, setNote] = useState<Note>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const refresh = () => api<Run[]>("/api/runs").then(setLog);
  const guard = async (label: string, work: () => Promise<void>) => {
    setBusy(label);
    setError("");
    try {
      await work();
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy("");
  };

  useEffect(() => {
    guard("load", async () => setData(await api("/api/changes")));
  }, []);

  if (!data) return <main><p>{error || "Loading…"}</p></main>;
  const change = data.changes.find((c) => c.key === key)!;
  const result = run?.result;

  return (
    <main>
      <h1>Will this change move anyone's money?</h1>
      <p className="lede">
        Before a change to reservation charges ships, replay last season's {data.bookings.toLocaleString("en-US")} slip
        bookings at {data.marinas} marinas through it and compare every cent with the ledger. Written by hand or by an AI
        assistant, a change ships only if it moves what it declared and nothing else. All data is invented.
      </p>

      <nav>
        {data.changes.map((c) => (
          <button key={c.key} className={c.key === key ? "pick on" : "pick"}
            onClick={() => { setKey(c.key); setRun(undefined); setNote(undefined); }}>
            {c.title}
          </button>
        ))}
      </nav>

      <section className="card">
        <p>{change.story}</p>
        <p><strong>Allowed to change:</strong> {change.scope}</p>
        <details>
          <summary>Show the Ruby code</summary>
          <pre>{change.source}</pre>
        </details>
        <button className="primary" disabled={!!busy}
          onClick={() => guard("replay", async () => { setNote(undefined); setRun(await api("/api/runs", { change: key })); })}>
          {busy === "replay" ? "Replaying…" : "Replay last season"}
        </button>
      </section>
      {error && <p className="error">{error}</p>}

      {run && result && (
        <>
          <section className={result.passed ? "verdict pass" : "verdict block"}>
            <h2>{result.passed ? "Passed" : "Blocked"}</h2>
            <dl>
              <div><dt>Replayed</dt><dd>{result.replayed.toLocaleString("en-US")}</dd></div>
              <div><dt>Changed as declared</dt><dd>{result.expected}</dd></div>
              <div><dt>Changed outside it</dt><dd>{result.unexpected}</dd></div>
              <div><dt>Books not balancing</dt><dd>{result.unbalanced}</dd></div>
            </dl>
            <div className="actions">
              <button className="primary" disabled={!result.passed || !!run.shipped_at || !!busy}
                onClick={() => guard("ship", async () => setRun(await api(`/api/runs/${run.id}/ship`, {})))}>
                {run.shipped_at ? "Shipped" : "Ship it"}
              </button>
              <button disabled={!!busy}
                onClick={() => guard("note", async () => setNote(await api(`/api/runs/${run.id}/note`, {})))}>
                {busy === "note" ? "Writing…" : "Draft note to the author"}
              </button>
            </div>
            {note && <blockquote>{note.text}<small>{note.note}</small></blockquote>}
          </section>

          <h3>Season totals, old code against new</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Currency</th><th>Line</th><th>Ledger</th><th>With change</th><th>Difference</th></tr></thead>
              <tbody>
                {[...result.totals].sort((a, b) => Number(moved(b)) - Number(moved(a))).flatMap((t) =>
                  t.columns.map((c) => (
                    <tr key={t.currency + c.column} className={c.before === c.after ? "" : "moved"}>
                      <td>{t.currency}</td><td>{COLUMN_NAMES[c.column]}</td>
                      <td>{money(c.before, t.currency)}</td><td>{money(c.after, t.currency)}</td>
                      <td>{delta(c.before, c.after, t.currency)}</td>
                    </tr>
                  )))}
              </tbody>
            </table>
          </div>

          {result.examples.length > 0 && (
            <>
              <h3>Bookings that change (first {result.examples.length} of {result.changed})</h3>
              <div className="scroll">
                <table>
                  <thead><tr><th>Booking</th><th>Marina</th><th>Nights</th><th>What moves</th><th>Finding</th></tr></thead>
                  <tbody>
                    {result.examples.map((e) => (
                      <tr key={e.reference}>
                        <td>{e.reference}</td>
                        <td>{e.marina}<small>{e.region}</small></td>
                        <td>{e.nights}</td>
                        <td>
                          {Object.entries(e.diff).map(([col, [a, b]]) => (
                            <div key={col}>{COLUMN_NAMES[col]}: {money(a, e.currency)} → {money(b, e.currency)}</div>
                          ))}
                        </td>
                        <td>
                          {!e.balanced ? <b className="bad">Does not balance</b>
                            : e.allowed ? <span className="good">As declared</span> : <b className="bad">Outside declaration</b>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      )}

      {log.length > 0 && (
        <>
          <h3>Release log</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Run</th><th>Change</th><th>Verdict</th><th>Shipped</th></tr></thead>
              <tbody>
                {log.map((r) => (
                  <tr key={r.id}>
                    <td>#{r.id}</td><td>{r.title}</td>
                    <td className={r.passed ? "good" : "bad"}>{r.passed ? "Passed" : "Blocked"}</td>
                    <td>{r.shipped_at ? "Yes" : "No"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
