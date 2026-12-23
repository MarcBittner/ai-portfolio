import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { amount, changedKey } from "./format";
import type { Books, Method, Report, SyncState, Trace } from "./types";

interface Picked { month: string; monthName: string; account: string }

export function App() {
  const [books, setBooks] = useState<Books>("all");
  const [report, setReport] = useState<Report | null>(null);
  const [sync, setSync] = useState<SyncState | null>(null);
  const [picked, setPicked] = useState<Picked | null>(null);
  const [trace, setTrace] = useState<Trace | null>(null);
  const [method, setMethod] = useState<Method>("agent");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const fail = useCallback((e: Error) => setError(e.message), []);

  useEffect(() => { api<Report>(`/api/report?books=${books}`).then(setReport, fail); }, [books, version, fail]);
  useEffect(() => { api<SyncState>("/api/sync").then(setSync, fail); }, [fail]);
  useEffect(() => {
    setTrace(null);
    if (!picked) return;
    const query = new URLSearchParams({ books, month: picked.month, account: picked.account });
    api<Trace>(`/api/lineage?${query}`).then(setTrace, fail);
  }, [picked, books, version, fail]);

  async function act(work: () => Promise<SyncState>) {
    setBusy(true);
    setError("");
    try {
      setSync(await work());
      setVersion((v) => v + 1);
    } catch (e) {
      fail(e as Error);
    } finally {
      setBusy(false);
    }
  }

  const runSync = () => act(() => api<SyncState>("/api/sync", { method }));
  const reset = () => {
    setPicked(null);
    return act(async () => {
      await api("/api/reset", {});
      return api<SyncState>("/api/sync");
    });
  };

  const changed = new Set(sync?.changed?.map((c) => changedKey(c.month, c.account)));

  return (
    <main>
      <header>
        <div>
          <h1>Group P&amp;L, traced to the transaction</h1>
          <p>Three companies, three currencies. New accounting data goes in only if the updated totals pass every check.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={reset}>Reset sample data</button>
      </header>
      {error && <p role="alert">{error}</p>}

      <section className="panel">
        <div className="bar">
          <h2>Profit and loss, US dollars</h2>
          <label>Books{" "}
            <select value={books} onChange={(e) => { setPicked(null); setBooks(e.target.value as Books); }}>
              <option value="all">All companies, consolidated</option>
              <option value="US">Harbor US (USD)</option>
              <option value="UK">Harbor UK (GBP)</option>
              <option value="DE">Harbor DE (EUR)</option>
            </select>
          </label>
        </div>
        <p className="hint">Select any amount to see the transactions behind it.</p>
        <div className="scroll">
          <table className="pl">
            <thead><tr><th>Line</th>{report?.months.map((m) => <th key={m.id}>{m.name}</th>)}</tr></thead>
            <tbody>
              {report?.rows.map((row) => (
                <tr key={row.label} className={row.account ? "" : "total"}>
                  <th scope="row">{row.label}</th>
                  {row.values.map((value, i) => {
                    const month = report.months[i];
                    const account = row.account;
                    const isPicked = picked?.account === account && picked?.month === month.id;
                    const isChanged = account !== null && changed.has(changedKey(month.id, account));
                    return (
                      <td key={month.id} className={isChanged ? "changed" : ""}>
                        {account ? (
                          <button className={isPicked ? "cell picked" : "cell"}
                            aria-label={`${account} ${month.name}`}
                            onClick={() => setPicked({ month: month.id, monthName: month.name, account })}>
                            {amount(value)}
                          </button>
                        ) : amount(value)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {report?.eliminated && (
          <p className="hint">Left out as intercompany fees, so the group does not count its own sales: {report.eliminated
            .map((v, i) => `${report.months[i].name} ${amount(v)}`).join(", ")}.</p>
        )}
      </section>

      {picked && trace && (
        <section className="panel" aria-live="polite">
          <h2>Behind {picked.account}, {picked.monthName}</h2>
          <p className={trace.ties ? "pass" : "fail"}>
            {trace.lines.length} transactions add up to {amount(trace.total)}. The report shows {amount(trace.cell)}.
          </p>
          <div className="scroll">
            <table>
              <thead><tr><th>Source id</th><th>Company</th><th>Date</th><th>Description</th><th>Booked</th>
                <th>Rate</th><th>US dollars</th></tr></thead>
              <tbody>
                {trace.lines.map((l) => (
                  <tr key={l.id}>
                    <td>{l.id}</td><td>{l.company}</td><td>{l.date}</td><td>{l.memo}</td>
                    <td>{amount(l.amount)} {l.currency}</td><td>{l.rate}</td><td>{amount(l.usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="panel">
        <h2>New data from the accounting system</h2>
        {sync && sync.pending.length > 0 ? (
          <div className="scroll">
            <table>
              <thead><tr><th>Change</th><th>Source id</th><th>Company</th><th>Line</th><th>Description</th>
                <th>Amount</th></tr></thead>
              <tbody>
                {sync.pending.map((c) => (
                  <tr key={c.id}><td>{c.kind}</td><td>{c.id}</td><td>{c.company}</td><td>{c.account}</td>
                    <td>{c.memo}</td><td>{amount(c.amount)} {c.currency}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p>All changes are in the report. Changed amounts are highlighted.</p>}
        <div className="bar">
          <label>Update method{" "}
            <select value={method} onChange={(e) => setMethod(e.target.value as Method)}>
              <option value="agent">Coding agent draft (planted bug)</option>
              <option value="reviewed">Reviewed update</option>
            </select>
          </label>
          <button disabled={busy || !sync?.pending.length} onClick={runSync}>Sync November changes</button>
        </div>
        <p className="hint">Both update only the totals that changed. Neither is trusted: a full rebuild from the raw
          transactions has to agree to the cent. The draft carries the kind of mistake a coding agent can make.</p>
        {sync?.published !== undefined && (
          <p role="status" className={sync.published ? "pass result" : "fail result"}>
            {sync.published ? "Published. Every check passed." : "Rejected. The report was not changed."}
          </p>
        )}
        <h3>{sync?.published === false ? "Checks on the rejected update" : "Checks"}</h3>
        <ul className="checks">
          {sync?.checks.map((c) => (
            <li key={c.name}>
              <span className={c.passed ? "pass" : "fail"}>{c.passed ? "Pass" : "Fail"}</span> {c.name}
              {c.detail.length > 0 && <ul>{c.detail.map((d) => <li key={d}>{d}</li>)}</ul>}
            </li>
          ))}
        </ul>
        {sync && sync.history.length > 0 && (
          <>
            <h3>Sync history</h3>
            <ul className="checks">
              {sync.history.map((h, i) => (
                <li key={i}>{h.method === "agent" ? "Coding agent draft" : "Reviewed update"}: {h.summary}</li>
              ))}
            </ul>
          </>
        )}
      </section>
      <footer>Invented companies, figures and exchange rates. All visitors share one copy of the data.</footer>
    </main>
  );
}
