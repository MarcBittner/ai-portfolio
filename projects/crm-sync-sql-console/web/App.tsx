import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Run = { source: string; mode: string; pages: number; fetched: number; upserted: number; duplicates: number; rejected: number; retries: number; seconds: number; log?: string[] };
type State = { events: number; contacts: { source: string; n: number }[]; runs: Run[]; samples: { title: string; sql: string }[] };
type Result = { columns: string[]; rows: unknown[][]; truncated: boolean; ms: number };

async function post<T>(url: string, body: unknown): Promise<T> {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.detail ?? "request failed");
  return j as T;
}

function App() {
  const [st, setSt] = useState<State | null>(null);
  const [last, setLast] = useState<Run | null>(null);
  const [busy, setBusy] = useState("");
  const [sql, setSql] = useState("");
  const [res, setRes] = useState<Result | null>(null);
  const [err, setErr] = useState("");

  const load = () => fetch("/api/state").then((r) => r.json()).then(setSt);
  useEffect(() => { load(); }, []);

  const sync = async (source: string, mode: string) => {
    setBusy(`${source}-${mode}`); setErr("");
    try { setLast(await post<Run>("/api/sync", { source, mode })); await load(); } catch (e) { setErr(String(e)); }
    setBusy("");
  };
  const query = async () => {
    setBusy("sql"); setErr("");
    try { setRes(await post<Result>("/api/sql", { sql })); } catch (e) { setErr(String(e)); setRes(null); }
    setBusy("");
  };
  const total = st?.contacts.reduce((a, c) => a + c.n, 0) ?? 0;

  return (
    <main>
      <h1>CRM API sync + SQL over {st ? st.events.toLocaleString() : "…"} events</h1>
      <p className="sub">
        Pull contacts from two third-party CRM APIs (Salesforce-shaped and HubSpot-shaped, simulated in this app) into one store, then answer
        questions with SQL against the usage events. The APIs are fakes with real quirks: paging styles differ, one page returns a 429, one
        record is a duplicate, some have no email.
      </p>
      <section>
        <h2><span>1</span> Sync the APIs</h2>
        <div className="row">
          {["salesforce", "hubspot"].map((s) => (
            <span key={s}>
              <button className="go" disabled={!!busy} onClick={() => sync(s, "full")}>Full sync {s}</button>{" "}
              <button disabled={!!busy} onClick={() => sync(s, "incremental")}>Incremental</button>{" "}
            </span>
          ))}
        </div>
        <p>Stored contacts: <b>{total.toLocaleString()}</b> {st?.contacts.map((c) => `${c.source} ${c.n.toLocaleString()}`).join(" · ")}</p>
        {last && (
          <>
            <table><tbody>
              <tr><th>pages</th><td>{last.pages}</td><th>fetched</th><td>{last.fetched}</td><th>upserted</th><td>{last.upserted}</td></tr>
              <tr><th>duplicates dropped</th><td>{last.duplicates}</td><th>rejected (no email)</th><td>{last.rejected}</td><th>429 retries</th><td>{last.retries}</td></tr>
            </tbody></table>
            <pre>{last.log?.join("\n")}</pre>
          </>
        )}
        <small>Run a full sync, then an incremental one: the second asks only for records changed since the stored watermark.</small>
      </section>
      <section>
        <h2><span>2</span> Ask a question in SQL</h2>
        <div className="row">
          {st?.samples.map((s) => <button key={s.title} className="chip" onClick={() => setSql(s.sql)}>{s.title}</button>)}
        </div>
        <textarea rows={6} value={sql} onChange={(e) => setSql(e.target.value)} placeholder="Pick a sample above, or write SELECT … FROM events / contacts" aria-label="sql" />
        <div className="row"><button className="go" disabled={!!busy || !sql.trim()} onClick={query}>Run query</button></div>
        <small>Read-only: one SELECT, 200 rows, 4 seconds. Tables: events(email, day, kind, seats), contacts(source, ext_id, email, name, company), sync_runs.</small>
        {err && <p className="bad">{err}</p>}
        {res && (
          <>
            <p><b>{res.rows.length}</b> rows in {res.ms} ms{res.truncated ? " (truncated at 200)" : ""}</p>
            <table>
              <thead><tr>{res.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{res.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{String(v)}</td>)}</tr>)}</tbody>
            </table>
          </>
        )}
      </section>
      {!!st?.runs.length && (
        <section>
          <h2>Sync history</h2>
          <table><tbody>{st.runs.map((r, i) => <tr key={i}><td>{r.source}</td><td>{r.mode}</td><td>{r.upserted} upserted</td><td>{r.retries} retries</td><td>{r.seconds}s</td></tr>)}</tbody></table>
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
