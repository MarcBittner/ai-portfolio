import { useEffect, useState } from "react";

const usd = (c) => (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
  return data;
}

function Lines({ lines }) {
  return (
    <table>
      <thead><tr><th>Invoice</th><th>Job</th><th className="n">Open balance</th><th className="n">Cash applied</th><th className="n">Discount</th></tr></thead>
      <tbody>{lines.map((l) => <tr key={l.invoice}><td>{l.invoice}</td><td>{l.job}</td><td className="n">{usd(l.balance)}</td><td className="n">{usd(l.apply)}</td><td className="n">{l.discount ? usd(l.discount) : "—"}</td></tr>)}</tbody>
    </table>
  );
}

function Result({ r, onDone }) {
  const [reason, setReason] = useState("");
  const [option, setOption] = useState(r.lines.length ? 0 : 1);
  const [err, setErr] = useState("");
  const [outcome, setOutcome] = useState(r.posted ? `Posted by the agent: ${usd(r.applied)} applied.` : "");
  const [note, setNote] = useState(null);
  const [noting, setNoting] = useState(false);
  const queued = !r.posted && !outcome;
  const act = async (path, body, msg) => {
    setErr("");
    try { await api(path, body); setOutcome(msg); onDone(); } catch (e) { setErr(e.message); }
  };
  const draft = async () => { setNoting(true); try { setNote(await api("/api/note", { id: r.id })); } catch (e) { setErr(e.message); } setNoting(false); };
  const chosen = option === 0 ? r.lines : r.alternatives[option - 1] || [];
  return (
    <div className="card" data-testid="result">
      <div className="row">
        <span className={`badge ${r.posted ? "AUTO" : "QUEUE"}`} data-testid="decision">{r.posted ? "AUTO-POSTED" : "SENT TO A PERSON"}</span>
        <span>{r.customer_name || "unknown payer"} · confidence <b>{r.confidence.toFixed(2)}</b> · evidence: {r.source} · applied <b>{usd(r.applied)}</b>
          {r.discounts > 0 && <> · discount <b>{usd(r.discounts)}</b></>}{r.unapplied > 0 && <> · unapplied <b>{usd(r.unapplied)}</b></>}</span>
      </div>
      {r.flags.length > 0 && <ul data-testid="flags">{r.flags.map((f, i) => <li key={i}><span className="block">{f.code}</span> {f.message}</li>)}</ul>}
      {r.evidence.length > 0 && <ul className="small">{r.evidence.map((e, i) => <li key={i}>{e}</li>)}</ul>}
      {r.model && <p className="small" data-testid="model-tag">A model made the pick: <span className="tag model">{r.model}</span> Code checked the amounts add up; a person still confirms. ({r.seconds}s)</p>}
      {r.lines.length > 0 && <Lines lines={r.lines} />}
      {r.alternatives.length > 1 && (
        <div data-testid="alternatives">
          <p className="small">Candidate sets that all add up to the payment:</p>
          {r.alternatives.map((alt, k) => (
            <label key={k} className="small" style={{ display: "block" }}>
              <input type="radio" name="opt" checked={option === k + 1} onChange={() => setOption(k + 1)} data-testid={`opt-${k + 1}`} /> {alt.map((l) => `${l.invoice} (${l.job}) ${usd(l.apply)}`).join(" + ")}
            </label>
          ))}
        </div>
      )}
      {queued ? (
        <div style={{ marginTop: 10 }}>
          {option > 0 && chosen.length > 0 && <p className="small">Will apply: {chosen.map((l) => l.invoice).join(", ")}</p>}
          <div className="row">
            <input type="text" placeholder="Reason (10+ characters, written to the audit log)" value={reason} onChange={(e) => setReason(e.target.value)} style={{ flex: 1 }} data-testid="reason" />
            <button className="primary" onClick={() => act("/api/approve", { id: r.id, option, reason }, `Posted by a person: ${usd(chosen.reduce((a, l) => a + l.apply, 0))}.`)} data-testid="approve">Approve and post</button>
            <button onClick={() => act("/api/reject", { id: r.id, reason }, "Rejected; ledger unchanged.")} data-testid="reject">Reject</button>
            <button onClick={draft} disabled={noting} data-testid="note-btn">{noting ? "Drafting…" : "Draft note to customer"}</button>
          </div>
        </div>
      ) : r.flags.length > 0 && <div className="row" style={{ marginTop: 8 }}><button onClick={draft} disabled={noting} data-testid="note-btn">{noting ? "Drafting…" : "Draft note to customer"}</button></div>}
      {outcome && <p data-testid="outcome"><b>{outcome}</b> Written to the audit log.</p>}
      {err && <p className="err" data-testid="error">{err}</p>}
      {note && <div className="small" data-testid="note"><b>Draft note</b> <span className="tag model">{note.by}</span><br />{note.text}</div>}
    </div>
  );
}

function EvalPanel({ checks }) {
  const [off, setOff] = useState("");
  const [out, setOut] = useState(null);
  const run = async () => setOut(await api("/api/eval", { disable: off ? [off] : [] }));
  return (
    <div className="card" data-testid="eval">
      <div className="row">
        <button onClick={run} data-testid="run-eval">Run eval</button>
        <label className="small">switch off a check: <select value={off} onChange={(e) => setOff(e.target.value)} data-testid="disable">
          <option value="">none</option>{checks.map((c) => <option key={c}>{c}</option>)}</select></label>
      </div>
      {out && (
        <div data-testid="eval-out">
          <p><span className={`badge ${out.passed ? "AUTO" : "QUEUE"}`} data-testid="gate">{out.passed ? "GATE PASSED" : "GATE FAILED"}</span>{" "}
            {out.n} labelled remittances · wrong auto-posts <b>{out.wrong_auto_posts}</b> · straight-through {out.straight_through} (model not used)</p>
          <table>
            <thead><tr><th>Class</th><th className="n">Cases</th><th className="n">Decided as labelled</th></tr></thead>
            <tbody>{Object.entries(out.classes).map(([k, v]) => <tr key={k}><td>{k}</td><td className="n">{v.n}</td><td className={`n ${v.accuracy < 1 ? "block" : ""}`}>{v.correct}</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [st, setSt] = useState(null);
  const [sid, setSid] = useState(null);
  const [pay, setPay] = useState(null);
  const [useModel, setUseModel] = useState(true);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const refresh = () => api("/api/state").then((s) => { setSt(s); return s; }).catch((e) => setError(e.message));
  const load = (s) => { setSid(s.id); setPay({ payer: s.payer, amount: s.amount, date: s.date, method: s.method, text: s.text }); setResult(null); setError(""); };
  useEffect(() => { refresh().then((s) => s && load(s.scenarios[0])); }, []);

  const run = async () => {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await api("/api/match", { ...pay, amount: Math.round(Number(pay.amount)), use_model: useModel })); refresh(); }
    catch (e) { setError(e.message); }
    setBusy(false);
  };
  const reset = async () => { await api("/api/reset", {}); setResult(null); refresh(); };

  if (!st || !pay) return <main>{error ? <p className="err">{error}</p> : "Loading…"}</main>;
  const customers = st.customers;
  const open = st.invoices.filter((i) => i.balance > 0);
  const scn = st.scenarios.find((s) => s.id === sid);
  return (
    <main>
      <h1>Cash application agent</h1>
      <p className="lead">A building-materials supplier receives payments with messy remittance text. Code matches each one to open invoices (terms {st.terms}), decides, and keeps the ledger. Only a payment that matches by invoice number, to the cent, with no flags (confidence at least {st.threshold}) posts itself. A model only breaks ties and drafts the customer note{st.gateway ? "" : "; none is connected here, so a person decides those"}.</p>
      <div className="row" data-testid="scenarios">
        {st.scenarios.map((s) => <button key={s.id} className={sid === s.id ? "on" : ""} onClick={() => load(s)} data-testid={`scn-${s.id}`}>{s.title}</button>)}
      </div>
      <p className="small">{scn?.blurb}</p>
      <div className="grid">
        <div className="card">
          <b>Incoming payment</b> <span className="small">(editable; amount in cents)</span>
          <div className="row" style={{ marginTop: 6 }}>
            <label className="small">payer <input type="text" value={pay.payer} onChange={(e) => setPay({ ...pay, payer: e.target.value })} data-testid="payer" /></label>
          </div>
          <div className="row" style={{ marginTop: 6 }}>
            <label className="small">amount <input type="number" value={pay.amount} onChange={(e) => setPay({ ...pay, amount: e.target.value })} style={{ width: 110 }} data-testid="amount" /></label>
            <b data-testid="amount-usd">{usd(Number(pay.amount) || 0)}</b>
            <label className="small">paid on <input type="text" value={pay.date} onChange={(e) => setPay({ ...pay, date: e.target.value })} style={{ width: 100 }} /></label>
            <span className="small">{pay.method}</span>
          </div>
        </div>
        <div className="card">
          <b>Remittance text</b>
          <textarea rows={5} value={pay.text} onChange={(e) => setPay({ ...pay, text: e.target.value })} data-testid="text" />
          <div className="row" style={{ marginTop: 8 }}>
            <button className="primary" onClick={run} disabled={busy} data-testid="run">{busy ? "Matching…" : "Apply payment"}</button>
            <label className="small"><input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} data-testid="use-model" /> let the model break ties</label>
            <button onClick={reset} data-testid="reset">Reset ledger</button>
          </div>
          {error && <p className="err" data-testid="error">{error}</p>}
        </div>
      </div>
      {result && <Result key={result.id} r={result} onDone={refresh} />}
      <h2>Open invoices (ledger)</h2>
      <div className="card" data-testid="ledger">
        <table>
          <thead><tr><th>Invoice</th><th>Customer</th><th>Job</th><th>Dated</th><th className="n">Amount</th><th className="n">Open balance</th></tr></thead>
          <tbody>{st.invoices.map((i) => <tr key={i.id} className={i.balance === 0 ? "small" : ""}><td>{i.id}</td><td>{customers[i.customer].name}</td><td>{i.job}</td><td>{i.date}</td><td className="n">{usd(i.amount)}</td><td className="n" data-testid={`bal-${i.id}`}>{usd(i.balance)}</td></tr>)}</tbody>
        </table>
        <p className="small">{open.length} open · {st.queue.length} payment(s) waiting for a person</p>
      </div>
      <h2>Eval and gate</h2>
      <EvalPanel checks={st.checks} />
      <h2>Audit log</h2>
      <div className="card" data-testid="audit">
        {st.audit.length === 0 ? <span className="small">Nothing posted yet.</span> : (
          <table><thead><tr><th>#</th><th>Payment</th><th>By</th><th>Action</th><th>Detail</th><th>At (UTC)</th></tr></thead>
            <tbody>{st.audit.map((a) => <tr key={a.seq}><td>{a.seq}</td><td>{a.payment_id}</td><td>{a.actor}</td><td>{a.action}</td><td>{a.detail}</td><td>{a.at}</td></tr>)}</tbody></table>
        )}
      </div>
      <p className="small">Synthetic data only. The ledger is a SQL schema in memory; amounts are integer cents. The ledger resets when the service restarts.</p>
      <p className="small free-model-note" style={{ fontSize: 12, textAlign: "center", marginTop: 24 }}>AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
    </main>
  );
}
