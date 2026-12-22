import { useCallback, useEffect, useState } from "react";
import { get, post } from "./api";
import { counts, money, retries, type Issue, type Run } from "./view";

interface Pipeline { id: string; name: string }
interface Catalog { accounts: { id: string; name: string; tier: string }[]; skus: { sku: string; name: string }[] }
interface Quote {
  tier: string; listPrice: number; discountPercent: number; unitPrice: number; available: number;
  short_: number; priceFrom: string; stockFrom: string; waiting: string[];
}
interface Entry { at: string; actor: string; detail: string }

const time = (at: string) => new Date(at).toLocaleTimeString();

export function App() {
  const [pipelines, setPipelines] = useState<Pipeline[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [issues, setIssues] = useState<Issue[]>([]);
  const [audit, setAudit] = useState<Entry[]>([]);
  const [catalog, setCatalog] = useState<Catalog>();
  const [quote, setQuote] = useState<Quote>();
  const [role, setRole] = useState("Support");
  const [ask, setAsk] = useState({ account: "hillcrest", sku: "QZIP-GRY-L", quantity: 24 });
  const [codes, setCodes] = useState<Record<number, string>>({});
  const [amounts, setAmounts] = useState<Record<number, string>>({});
  const [open, setOpen] = useState<number>();
  const [notice, setNotice] = useState<{ text: string; bad: boolean }>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [p, r, i, a, c] = await Promise.all([
      get<Pipeline[]>("/api/pipelines"), get<Run[]>("/api/runs"), get<Issue[]>("/api/issues"),
      get<Entry[]>("/api/audit"), get<Catalog>("/api/catalog"),
    ]);
    setPipelines(p); setRuns(r); setIssues(i); setAudit(a); setCatalog(c);
  }, []);

  useEffect(() => { load().catch((e) => setNotice({ text: e.message, bad: true })); }, [load]);

  useEffect(() => {
    if (ask.quantity < 1) return;
    get<Quote>(`/api/quote?account=${ask.account}&sku=${ask.sku}&quantity=${ask.quantity}`)
      .then(setQuote).catch((e) => setNotice({ text: e.message, bad: true }));
  }, [ask, runs, issues]);

  async function act(path: string, body?: unknown) {
    setBusy(true);
    try {
      const { message } = await post(path, body);
      setNotice({ text: message, bad: false });
      setOpen(undefined);
      if (path === "/api/reset") { setCodes({}); setAmounts({}); }
    } catch (e) {
      setNotice({ text: (e as Error).message, bad: true });
    }
    await load();
    setBusy(false);
  }

  const name = (id: string) => pipelines.find((p) => p.id === id)?.name ?? id;
  const shown = runs.find((r) => r.id === open) ?? runs[0];

  return (
    <main>
      <header>
        <h1>Why is this buyer seeing the wrong price or stock?</h1>
        <p>ERP syncs for a wholesale apparel brand, with every record that did not land and why. All data is invented.</p>
        <div className="row">
          <label>Acting as{" "}
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option>Support</option><option>Account manager</option>
            </select>
          </label>
          <button disabled={busy} onClick={() => act("/api/reset")}>Reset sample data</button>
        </div>
      </header>
      {notice && <p role="status" className={notice.bad ? "notice bad" : "notice"}>{notice.text}</p>}

      <section>
        <h2>Buyer check</h2>
        <div className="row">
          <label>Account{" "}
            <select value={ask.account} onChange={(e) => setAsk({ ...ask, account: e.target.value })}>
              {catalog?.accounts.map((a) => <option key={a.id} value={a.id}>{a.name} (tier {a.tier})</option>)}
            </select>
          </label>
          <label>Item{" "}
            <select value={ask.sku} onChange={(e) => setAsk({ ...ask, sku: e.target.value })}>
              {catalog?.skus.map((s) => <option key={s.sku} value={s.sku}>{s.name}</option>)}
            </select>
          </label>
          <label>Quantity{" "}
            <input type="number" min={1} value={ask.quantity} onChange={(e) => setAsk({ ...ask, quantity: Number(e.target.value) })} />
          </label>
        </div>
        {quote && (
          <div className="quote">
            <div>
              <strong>{money(quote.unitPrice)}</strong> each
              <small>Tier {quote.tier} price {money(quote.listPrice)}, {quote.discountPercent}% volume break. {quote.priceFrom}.</small>
            </div>
            <div>
              <strong>{quote.available}</strong> in stock
              <small>{quote.short_ > 0 ? `${quote.short_} short for this order. ` : "Covers this order. "}{quote.stockFrom}.</small>
            </div>
          </div>
        )}
        {quote?.waiting.map((w) => <p key={w} className="warn">Not yet on the platform: {w}</p>)}
      </section>

      <section>
        <h2>Records that need a person ({issues.length})</h2>
        {issues.length === 0 ? <p>Nothing is waiting.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Record</th><th>Why it stopped</th><th>Action</th></tr></thead>
              <tbody>
                {issues.map((i) => (
                  <tr key={i.id}>
                    <td><b>{i.externalId}</b><br />{i.code}{i.tier && ` tier ${i.tier}`}<br /><small>{name(i.pipeline)}</small></td>
                    <td><span className={`tag ${i.status}`}>{i.status}</span> {i.reason}</td>
                    <td>
                      {i.status === "held" ? (
                        <div className="row">
                          <button disabled={busy} onClick={() => act(`/api/issues/${i.id}/approve`, { role })}>Approve price</button>
                          <button disabled={busy} onClick={() => act(`/api/issues/${i.id}/decline`, { role })}>Decline</button>
                        </div>
                      ) : (
                        <div className="row">
                          <label>Item code{" "}
                            <input className="code" value={codes[i.id] ?? i.code} onChange={(e) => setCodes({ ...codes, [i.id]: e.target.value })} />
                          </label>
                          <label>Value{" "}
                            <input type="number" step="0.01" value={amounts[i.id] ?? i.amount} onChange={(e) => setAmounts({ ...amounts, [i.id]: e.target.value })} />
                          </label>
                          <button disabled={busy} onClick={() => act(`/api/issues/${i.id}/replay`, {
                            role, code: codes[i.id] ?? i.code, amount: Number(amounts[i.id] ?? i.amount),
                          })}>Fix and replay</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section>
        <h2>Sync runs</h2>
        <div className="row">
          {pipelines.map((p) => (
            <button key={p.id} disabled={busy} onClick={() => act(`/api/pipelines/${p.id}/run`)}>Run {p.name}</button>
          ))}
        </div>
        {shown && (
          <div className="steps">
            <h3>Run {shown.id}: {name(shown.pipeline)}, {shown.status}. {counts(shown)}.</h3>
            <ol>
              {shown.steps.map((s) => (
                <li key={s.name}>
                  <b>{s.name}</b>
                  {s.attempts.map((a) => (
                    <div key={a.number} className={a.ok ? "ok" : "fail"}>
                      {a.ok ? "✓" : "✗"} attempt {a.number}{a.waitedMs > 0 && `, after ${a.waitedMs} ms`}: {a.message}
                    </div>
                  ))}
                </li>
              ))}
            </ol>
          </div>
        )}
        <div className="scroll">
          <table>
            <thead><tr><th>Run</th><th>Sync</th><th>Time</th><th>Result</th><th>Retries</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td><button className="link" onClick={() => setOpen(r.id)}>{r.id}</button></td>
                  <td>{name(r.pipeline)}</td><td>{time(r.at)}</td><td>{counts(r)}</td><td>{retries(r)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Audit trail</h2>
        <ul className="audit">
          {audit.map((a, n) => <li key={n}><small>{time(a.at)}</small> <b>{a.actor}</b> {a.detail}</li>)}
        </ul>
      </section>
    </main>
  );
}
