import { useCallback, useEffect, useState } from "react";
import { CURRENCIES, call, money } from "./api";

type Tab = "customer" | "wallet" | "ops";
type Sample = { label: string; expect: string; app: Record<string, unknown> };

export function App() {
  const [tab, setTab] = useState<Tab>("customer");
  const [state, setState] = useState<any>({ account: null, payments: [], cases: [], audit: [] });
  const refresh = useCallback(async () => setState((await call("GET", "/api/state")).data), []);
  useEffect(() => void refresh(), [refresh]);

  const done = {
    onboard: Boolean(state.account),
    pay: state.payments.some((p: any) => p.status === "settled"),
    hold: state.cases.some((c: any) => c.kind === "payment"),
    ticket: state.audit.some((a: any) => a.event.startsWith("ticket.")),
  };
  return (
    <main>
      <h1>Neobank onboarding and risk desk</h1>
      <p className="sub">One customer journey and the back-office that runs it: KYC onboarding, multi-currency payments with FX, rewards, a risk review queue and support triage, on one API and one ledger.</p>
      <ol className="steps" aria-label="guided path">
        <li className={done.onboard ? "done" : ""}>1. Customer: pick the clean applicant and open an account.</li>
        <li className={done.pay ? "done" : ""}>2. Wallet: send 100 USD to MYR, then click Send again with the same key and see it collapse.</li>
        <li className={done.hold ? "done" : ""}>3. Wallet: send 3,000 USD; risk holds it. Ops: approve it.</li>
        <li className={done.ticket ? "done" : ""}>4. Ops: file the "charged twice" ticket and read the ledger-backed answer.</li>
      </ol>
      <div className="tabs">
        {(["customer", "wallet", "ops"] as Tab[]).map((t) => (
          <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>
            {t === "customer" ? "Customer onboarding" : t === "wallet" ? "Wallet and payments" : "Ops and risk"}
          </button>
        ))}
        <button onClick={async () => { await call("POST", "/api/reset"); await refresh(); }}>Reset</button>
      </div>
      {tab === "customer" && <Onboarding refresh={refresh} />}
      {tab === "wallet" && <Wallet state={state} refresh={refresh} />}
      {tab === "ops" && <Ops state={state} refresh={refresh} />}
    </main>
  );
}

function Onboarding({ refresh }: { refresh: () => Promise<void> }) {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [form, setForm] = useState<Record<string, any>>({});
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    call<Sample[]>("GET", "/api/samples").then((r) => {
      setSamples(r.data);
      setForm(r.data[0].app);
    });
  }, []);
  const set = (k: string, v: unknown) => setForm({ ...form, [k]: v });
  const submit = async () => {
    const r = await call("POST", "/api/onboard", form);
    setError(r.status === 200 ? "" : r.data.error);
    setResult(r.status === 200 ? r.data : null);
    await refresh();
  };
  return (
    <div className="card">
      <div className="row">
        {samples.map((s) => (
          <button key={s.label} className="act alt" onClick={() => { setForm(s.app); setResult(null); }}>{s.label}</button>
        ))}
      </div>
      <div className="row">
        {["name", "email", "country", "birthYear", "docExpiry", "monthlyVolumeUsd"].map((k) => (
          <label key={k}>{k}<input aria-label={k} value={String(form[k] ?? "")} onChange={(e) => set(k, e.target.value)} /></label>
        ))}
        <label>docType
          <select aria-label="docType" value={String(form.docType ?? "passport")} onChange={(e) => set("docType", e.target.value)}>
            <option>passport</option><option>national-id</option><option>driving-licence</option>
          </select>
        </label>
      </div>
      <button className="act" onClick={submit}>Submit application</button>
      {error && <p className="err">{error}</p>}
      {result && (
        <div data-testid="kyc-result">
          <p>Decision: <span className={`pill ${result.decision}`}>{result.decision}</span> · risk score {result.assessment.score}/100</p>
          <ul>{result.assessment.reasons.map((r: string) => <li key={r}>{r}</li>)}</ul>
          {result.account && <p>Account {result.account.id} opened with a simulated 10,000.00 USD starting balance.</p>}
          {result.caseId && <p>Sent to the review queue as {result.caseId}. Open the Ops tab to decide it.</p>}
        </div>
      )}
    </div>
  );
}

function Wallet({ state, refresh }: { state: any; refresh: () => Promise<void> }) {
  const [f, setF] = useState({ from: "USD", to: "MYR", amount: "100", category: "general" });
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [quote, setQuote] = useState<any>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => {
    if (!Number(f.amount)) return setQuote(null);
    call("POST", "/api/quote", f).then((r) => setQuote(r.status === 200 ? r.data : null));
  }, [f]);
  const send = async () => {
    const r = await call("POST", "/api/payments", f, { "idempotency-key": key });
    if (r.status >= 400) setMsg(r.data.error);
    else if (r.data.duplicate) setMsg(`Same key: returned ${r.data.payment.id} again, nothing was charged twice.`);
    else if (r.data.payment.status === "held") setMsg(`Held for review (${r.data.payment.note}). See the Ops tab.`);
    else setMsg(`Settled ${r.data.payment.id}; earned ${r.data.payment.points} points.`);
    await refresh();
  };
  const a = state.account;
  if (!a) return <div className="card">Open an account on the Customer tab first.</div>;
  const set = (k: string, v: string) => {
    setF({ ...f, [k]: v });
    setKey(crypto.randomUUID());
  };
  return (
    <>
      <div className="card">
        <b>{a.id}</b> · {a.holder} · {a.points} points ({state.tier})
        <div className="row">{CURRENCIES.map((c) => <span key={c} className="pill approve">{c} {money(a.balance[c])}</span>)}</div>
      </div>
      <div className="card">
        <div className="row">
          <label>From<select aria-label="from" value={f.from} onChange={(e) => set("from", e.target.value)}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select></label>
          <label>To<select aria-label="to" value={f.to} onChange={(e) => set("to", e.target.value)}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</select></label>
          <label>Amount<input aria-label="amount" value={f.amount} onChange={(e) => set("amount", e.target.value)} /></label>
          <label>Category<select aria-label="category" value={f.category} onChange={(e) => set("category", e.target.value)}><option>general</option><option>travel</option><option>fx</option></select></label>
        </div>
        {quote && <p className="muted">Quote: 1 {f.from} = {quote.rate.toFixed(4)} {f.to} (mid {quote.mid.toFixed(4)}, 0.6% spread). You send {f.amount} and they receive {money(quote.receivedMinor)} {f.to}.</p>}
        <div className="row">
          <button className="act" onClick={send}>Send</button>
          <button className="act alt" onClick={() => setKey(crypto.randomUUID())}>New payment key</button>
          <span className="muted">Idempotency key: {key.slice(0, 8)}</span>
        </div>
        {msg && <p data-testid="pay-msg">{msg}</p>}
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Ref</th><th>Sent</th><th>Received</th><th>Status</th><th>Points</th></tr></thead>
          <tbody>
            {state.payments.map((p: any) => (
              <tr key={p.id}><td>{p.id}</td><td>{money(p.amountMinor)} {p.from}</td><td>{money(p.receivedMinor)} {p.to}</td><td><span className={`pill ${p.status}`}>{p.status}</span> {p.note}</td><td>{p.points}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Ops({ state, refresh }: { state: any; refresh: () => Promise<void> }) {
  const [text, setText] = useState("I think I was charged twice for my transfer");
  const [ticket, setTicket] = useState<any>(null);
  const decide = async (id: string, verb: "approve" | "reject") => {
    await call("POST", `/api/cases/${id}/${verb}`);
    await refresh();
  };
  const file = async () => {
    const r = await call("POST", "/api/support", { text });
    setTicket(r.status === 200 ? r.data : { reply: r.data.error, actions: [], category: "error", priority: "normal" });
    await refresh();
  };
  return (
    <>
      <div className="card">
        <b>Review queue</b>
        {state.cases.length === 0 && <p className="muted">No cases yet. Submit the expired-passport applicant or a 3,000 USD payment.</p>}
        <table>
          <tbody>
            {state.cases.map((c: any) => (
              <tr key={c.id}>
                <td>{c.id}</td><td>{c.kind}</td><td>{c.subject}<br /><span className="muted">{c.reasons.join(" ")}</span></td>
                <td><span className={`pill ${c.status}`}>{c.status}</span></td>
                <td>{c.status === "open" && <><button className="act" onClick={() => decide(c.id, "approve")}>Approve {c.id}</button> <button className="act alt" onClick={() => decide(c.id, "reject")}>Reject</button></>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card">
        <b>Support triage</b>
        <div className="row">
          <textarea aria-label="support message" rows={2} cols={60} value={text} onChange={(e) => setText(e.target.value)} />
          <button className="act" onClick={file}>File ticket</button>
        </div>
        {ticket && (
          <div data-testid="ticket">
            <p><span className="pill review">{ticket.category}</span> priority {ticket.priority} · actions: {ticket.actions.join("; ")}</p>
            <p>{ticket.reply}</p>
          </div>
        )}
      </div>
      <div className="card">
        <b>Audit log</b>
        <table><tbody>{[...state.audit].reverse().map((a: any, i: number) => <tr key={i}><td>{a.actor}</td><td>{a.event}</td><td>{a.detail}</td></tr>)}</tbody></table>
      </div>
    </>
  );
}
