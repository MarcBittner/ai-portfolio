import { useEffect, useState } from "react";
import { api, type Figure, type Replay, type State } from "./api";
import { money, signed } from "./format";

type Tab = "call" | "parity" | "records";
type Act = (path: string, body?: unknown) => Promise<void>;

export function App() {
  const [state, setState] = useState<State>();
  const [tab, setTab] = useState<Tab>("call");
  const [error, setError] = useState("");

  const act: Act = async (path, body = {}) => {
    setError("");
    try {
      setState(await api<State>(path, body));
    } catch (e) {
      setError((e as Error).message);
    }
  };
  useEffect(() => {
    api<State>("/api/state").then(setState, (e: Error) => setError(e.message));
  }, []);

  if (!state) return <main><p>{error || "Loading the fund..."}</p></main>;
  const tabs: [Tab, string][] = [["call", "Capital call"], ["parity", "Old vs new"], ["records", "Posted runs"]];
  return (
    <main>
      <header>
        <div>
          <h1>Capital call allocation</h1>
          <p>{state.fund}. Moving the calculation out of the desktop app without moving a cent by accident.</p>
        </div>
        <button onClick={() => act("/api/reset")}>Reset sample data</button>
      </header>
      <p className={state.gate.open ? "banner ok" : "banner warn"}>
        {state.gate.open
          ? "New service cleared: every difference has a decision and every call reconciles."
          : `New service blocked: ${state.gate.blockers.length} open item(s). See Old vs new.`}
      </p>
      <nav>
        {tabs.map(([id, label]) => (
          <button key={id} className={tab === id ? "active" : ""} onClick={() => { setTab(id); setError(""); }}>{label}</button>
        ))}
      </nav>
      {error && <p className="banner bad" role="alert">{error}</p>}
      {tab === "call" && <CallView state={state} act={act} />}
      {tab === "parity" && <ParityView state={state} act={act} />}
      {tab === "records" && <RecordsView state={state} act={act} onError={setError} />}
    </main>
  );
}

const name = (state: State, id: string) => state.investors.find((i) => i.id === id)?.name ?? id;

function CallView({ state, act }: { state: State; act: Act }) {
  const [callId, setCallId] = useState("q2");
  const [picked, setPicked] = useState<{ investor: string; part: "fee" | "investment" | "expenses" }>({ investor: "teachers", part: "investment" });
  const call = state.calls.find((c) => c.id === callId)!;
  const figure: Figure = call.run.lines.find((l) => l.investorId === picked.investor)![picked.part];
  const posted = state.records.some((r) => r.callId === call.id);
  const cell = (investor: string, part: "fee" | "investment" | "expenses", value: number) => (
    <td>
      <button className={"num" + (picked.investor === investor && picked.part === part ? " active" : "")}
        onClick={() => setPicked({ investor, part })}>{money(value)}</button>
    </td>
  );
  return (
    <>
      <div className="row">
        <label>Call{" "}
          <select value={callId} onChange={(e) => setCallId(e.target.value)}>
            {state.calls.map((c) => <option key={c.id} value={c.id}>{c.name}: {c.deal}</option>)}
          </select>
        </label>
        <button className="primary" disabled={posted} onClick={() => act(`/api/calls/${call.id}/post`)}>
          {posted ? "Posted" : "Post this call"}
        </button>
      </div>
      <div className="stats">
        <div><span>Due</span><strong>{money(call.run.expected)}</strong></div>
        <div><span>Allocated</span><strong>{money(call.run.allocated)}</strong></div>
        <div className={call.run.shortfall === 0 ? "ok" : "bad"}><span>Difference</span><strong>{money(call.run.shortfall)}</strong></div>
      </div>
      <p className="hint">These are the new service's figures, with any desktop behaviour you chose to keep. Click any amount to see where it comes from.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Investor</th><th>Management fee</th><th>Investment</th><th>Expenses</th><th>Total</th></tr></thead>
          <tbody>
            {call.run.lines.map((l) => (
              <tr key={l.investorId}>
                <td>{name(state, l.investorId)}{call.excused.includes(l.investorId) && <em> excused</em>}</td>
                {cell(l.investorId, "fee", l.fee.amount)}
                {cell(l.investorId, "investment", l.investment.amount)}
                {cell(l.investorId, "expenses", l.expenses.amount)}
                <td>{money(l.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="card">
        <h2>Trace: {name(state, picked.investor)}, {picked.part === "fee" ? "management fee" : picked.part}</h2>
        <dl>
          <dt>Formula</dt><dd>{figure.formula}</dd>
          <dt>Before rounding</dt><dd>{figure.unrounded.toLocaleString("en-US", { maximumFractionDigits: 6 })}</dd>
          <dt>Penny adjustment</dt><dd>{signed(figure.pennyAdjustment)}</dd>
          <dt>Amount</dt><dd><strong>{money(figure.amount)}</strong></dd>
        </dl>
      </section>
    </>
  );
}

function ParityView({ state, act }: { state: State; act: Act }) {
  return (
    <>
      <p className="hint">The desktop calculation and the new service run side by side on all three calls. Each difference is split by cause, and the parts add up to the cent.</p>
      {state.causes.map((c) => <CauseCard key={c.id} state={state} act={act} cause={c} />)}
      {!state.gate.open && (
        <section className="card">
          <h2>Why the service cannot replace the desktop yet</h2>
          <ul>{state.gate.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
        </section>
      )}
      <h2>Differences by investor</h2>
      <div className="scroll">
        <table className="names">
          <thead><tr><th>Call</th><th>Investor</th><th>Desktop</th><th>Service</th>{state.causes.map((c) => <th key={c.id}>{c.title}</th>)}</tr></thead>
          <tbody>
            {state.differences.map((d) => (
              <tr key={d.callId + d.investorId}>
                <td>{d.callId.toUpperCase()}</td><td>{name(state, d.investorId)}</td>
                <td>{money(d.desktop)}</td><td>{money(d.service)}</td>
                {state.causes.map((c) => <td key={c.id}>{d.byCause[c.id] ? signed(d.byCause[c.id]) : ""}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function CauseCard({ state, act, cause }: { state: State; act: Act; cause: State["causes"][number] }) {
  const decision = state.decisions.find((d) => d.cause === cause.id);
  const [reason, setReason] = useState("");
  const count = state.differences.filter((d) => d.byCause[cause.id]).length;
  const decide = (adopt: boolean) => act("/api/decisions", { cause: cause.id, adopt, reason });
  return (
    <section className="card" data-cause={cause.id}>
      <h2>{cause.title} <small>{count} line(s) differ</small></h2>
      <p><b>Desktop:</b> {cause.desktop}<br /><b>Service:</b> {cause.service}</p>
      <div className="row">
        <input aria-label={`Reason for ${cause.title}`} placeholder="Reason (kept as the decision record)" value={reason} maxLength={300}
          onChange={(e) => setReason(e.target.value)} />
        <button className="primary" onClick={() => decide(true)}>Adopt new behaviour</button>
        <button onClick={() => decide(false)}>Keep desktop behaviour</button>
      </div>
      {decision && <p className="banner ok">{decision.adopt ? "Adopted new" : "Kept desktop"}: {decision.reason}</p>}
    </section>
  );
}

function RecordsView({ state, act, onError }: { state: State; act: Act; onError: (m: string) => void }) {
  const [result, setResult] = useState<{ id: number; text: string[] }>();
  const [investor, setInvestor] = useState("family");
  const [amount, setAmount] = useState("20000000");

  const replay = async (id: number) => {
    try {
      const r = await api<Replay>(`/api/records/${id}/replay`, {});
      setResult({
        id,
        text: [
          r.matches ? "Replayed from stored inputs: every line matches to the cent." : "Replay does NOT match the posted lines.",
          r.hashIntact ? "Record hash is intact." : "Record hash does NOT match.",
          r.changed.length === 0 ? "Today's inputs give the same amounts." : `Calculated with today's inputs, ${r.changed.length} line(s) would now differ:`,
          ...r.changed.map((c) => `${name(state, c.investorId)}: posted ${money(c.posted)}, today ${money(c.today)}`),
        ],
      });
    } catch (e) {
      onError((e as Error).message);
    }
  };
  const overwrite = async (id: number) => {
    try {
      const r = await api<{ refusal: string }>(`/api/records/${id}/overwrite`, {});
      setResult({ id, text: [`The database refused: ${r.refusal}`] });
    } catch (e) {
      onError((e as Error).message);
    }
  };

  return (
    <>
      <section className="card">
        <h2>Change an input after posting</h2>
        <div className="row">
          <select aria-label="Investor" value={investor} onChange={(e) => setInvestor(e.target.value)}>
            {state.investors.map((i) => <option key={i.id} value={i.id}>{i.name} ({money(i.commitment)})</option>)}
          </select>
          <input aria-label="New commitment" inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value.replace(/\D/g, ""))} />
          <button onClick={() => { setResult(undefined); act(`/api/investors/${investor}/commitment`, { amount: Number(amount) }); }}>Correct commitment</button>
        </div>
      </section>
      {state.records.length === 0 && <p>Nothing posted yet. Clear the new service, then press <b>Post this call</b> on the Capital call tab.</p>}
      {state.records.map((r) => (
        <section key={r.id} className="card">
          <h2>{state.calls.find((c) => c.id === r.callId)?.name}: {money(r.total)}</h2>
          <p className="hint">Posted {r.postedAt}. Hash <code>{r.hash.slice(0, 16)}</code></p>
          <div className="row">
            <button className="primary" onClick={() => replay(r.id)}>Replay</button>
            <button onClick={() => overwrite(r.id)}>Try to overwrite</button>
          </div>
          {result?.id === r.id && <ul className="result">{result.text.map((t) => <li key={t}>{t}</li>)}</ul>}
        </section>
      ))}
    </>
  );
}
