import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Change, Finding, GateResult, MoneyPath } from "../src/engine/gate.js";
import type { Market, Quote, Switches } from "../src/engine/ticket.js";
import "./style.css";

interface State {
  changes: Change[]; paths: Record<MoneyPath, string>; markets: Market[]; balance: number;
  switches: Switches; effects: Record<MoneyPath, string>;
}

const session = sessionStorage.getItem("s") ?? Math.random().toString(36).slice(2) + Date.now().toString(36);
sessionStorage.setItem("s", session);

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "x-session": session, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const json = await res.json().catch(() => ({ error: "The server did not answer. Try again in a moment." }));
  if (!res.ok) throw new Error(json.error ?? "request failed");
  return json as T;
}

const VERDICT: Record<GateResult["verdict"], string> = {
  blocked: "Blocked", "two-reviewers": "Needs two reviewers", "one-reviewer": "Needs one reviewer", "auto-merge": "Can auto-merge",
};

function Gate({ state }: { state: State }) {
  const [results, setResults] = useState<Record<string, GateResult>>({});
  const [open, setOpen] = useState("c1");
  const [error, setError] = useState("");
  const change = state.changes.find((c) => c.id === open)!;
  const result = results[open];

  async function run(ids: string[]) {
    setError("");
    try {
      for (const id of ids) {
        const r = await api<GateResult>("/api/gate", { id });
        setResults((prev) => ({ ...prev, [id]: r }));
      }
    } catch (e) { setError((e as Error).message); }
  }

  const done = Object.values(results);
  const agents = state.changes.filter((c) => c.author === "agent");
  const count = (v: GateResult["verdict"]) => done.filter((r) => r.verdict === v).length;

  return (
    <>
      <div className="bar">
        <p>{state.changes.length} changes wait to ship this week. Each one runs against the same replayed trading hour as main.</p>
        <button className="primary" onClick={() => run(state.changes.map((c) => c.id))}>Replay all changes</button>
      </div>
      {done.length === state.changes.length && (
        <div className="stats">
          <div><b>{agents.length} of {state.changes.length}</b>written by agents</div>
          <div><b>{count("blocked")}</b>blocked before merge</div>
          <div><b>{agents.filter((c) => results[c.id]?.verdict === "blocked").length} of {agents.length}</b>agent changes blocked</div>
          <div><b>{count("auto-merge")}</b>safe to auto-merge</div>
        </div>
      )}
      <div className="split">
        <ul className="list">
          {state.changes.map((c) => (
            <li key={c.id}>
              <button className={c.id === open ? "item on" : "item"} onClick={() => setOpen(c.id)}>
                <span>{c.title}</span>
                <small>{c.author === "agent" ? "Agent" : "Engineer"} · {c.surface}</small>
                {results[c.id] && <em className={results[c.id]!.verdict}>{VERDICT[results[c.id]!.verdict]}</em>}
              </button>
            </li>
          ))}
        </ul>
        <section className="card">
          <h2>{change.title}</h2>
          <p className="muted">
            {change.touches.length ? `Money path: ${change.touches.map((p) => state.paths[p]).join(", ")}` : "No money path touched"}
          </p>
          <pre>{change.diff.map((l, i) => <span key={i} className={l.startsWith("+") ? "add" : "del"}>{l + "\n"}</span>)}</pre>
          <button className="primary" onClick={() => run([open])}>Run replay</button>
          {error && <p className="warn">{error}</p>}
          {result && (
            <>
              <p className={`verdict ${result.verdict}`}><b>{VERDICT[result.verdict]}</b> · risk tier {result.tier}. {result.reason}</p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Replay result</th><th>Main</th><th>This change</th></tr></thead>
                  <tbody>
                    {result.findings.map((f: Finding) => (
                      <tr key={f.label} className={f.breach ? "breach" : f.differs ? "differs" : ""}>
                        <td>{f.label}</td><td>{f.main}</td><td>{f.change}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}

function Ticket({ state }: { state: State }) {
  const [market, setMarket] = useState(state.markets[0]!.id);
  const [side, setSide] = useState("buy");
  const [dollars, setDollars] = useState(1000);
  const [leverage, setLeverage] = useState(20);
  const [q, setQ] = useState<Quote | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [error, setError] = useState("");
  const m = state.markets.find((x) => x.id === market)!;
  const input = { market, side, dollars, leverage: Math.min(leverage, m.maxLeverage) };

  useEffect(() => {
    let live = true;
    setMessage(null);
    api<Quote>("/api/quote", input)
      .then((r) => { if (live) { setQ(r); setError(""); } })
      .catch((e: Error) => { if (live) { setQ(null); setError(e.message); } });
    return () => { live = false; };
  }, [market, side, dollars, leverage]);

  async function submit() {
    try {
      const r = await api<{ accepted: boolean; message: string; quote: Quote }>("/api/order", input);
      setQ(r.quote);
      setMessage({ ok: r.accepted, text: r.message });
    } catch (e) { setError((e as Error).message); }
  }

  const rows: [string, string][] = q ? [
    ["Average fill price", `${q.average}`], ["Price levels taken", `${q.levels}`],
    ["Slippage from mid", `${q.slippageBps} bps`],
    ["Position size", `$${q.notional.toLocaleString("en-US")}`],
    ["Your money at risk", `$${q.margin.toLocaleString("en-US")}`],
    ["Liquidation price", q.liquidation === null ? "None at 1x" : `${q.liquidation.toFixed(2)} (${q.moveToLiquidationPct}% away)`],
    ["Lost on a 10% move against you", `$${q.lossOnTenPct.toLocaleString("en-US")}`],
    ["Fee", `$${q.fee}`],
    ["Funding per day (minus means you receive)", `$${q.fundingPerDay}`],
  ] : [];

  return (
    <div className="split">
      <section className="card">
        <h2>Order ticket</h2>
        <p className="muted">One balance: ${state.balance.toLocaleString("en-US")}</p>
        <label>Market
          <select value={market} onChange={(e) => setMarket(e.target.value)}>
            {state.markets.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </select>
        </label>
        <label>Side
          <select value={side} onChange={(e) => setSide(e.target.value)}>
            <option value="buy">Buy (long)</option><option value="sell">Sell (short)</option>
          </select>
        </label>
        <label>Amount in dollars
          <input type="number" min={1} max={state.balance} value={dollars} onChange={(e) => setDollars(Number(e.target.value))} />
        </label>
        <label>Leverage: {input.leverage}x
          <input type="range" min={1} max={Math.max(m.maxLeverage, 2)} disabled={m.maxLeverage === 1} value={input.leverage}
            onChange={(e) => setLeverage(Number(e.target.value))} />
        </label>
        <p className="muted">{m.note}</p>
        <button className="primary" onClick={submit}>Place order</button>
        {message && <p className={message.ok ? "verdict auto-merge" : "verdict blocked"}>{message.text}</p>}
        {error && <p className="warn">{error}</p>}
      </section>
      <section className="card">
        <h2>Before you press</h2>
        {q?.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
        <div className="scroll"><table><tbody>{rows.map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}</tbody></table></div>
      </section>
    </div>
  );
}

function KillSwitches({ state, onChange }: { state: State; onChange: (s: Switches) => void }) {
  const [error, setError] = useState("");
  return (
    <section className="card">
      <h2>Kill switches</h2>
      <p className="muted">One switch per money path. The server checks them on each order. These affect your visit only.</p>
      {(Object.keys(state.effects) as MoneyPath[]).map((p) => (
        <div className="switch" key={p}>
          <div><b>{state.paths[p]}</b><small>{state.effects[p]}</small></div>
          <button aria-pressed={!state.switches[p]} className={state.switches[p] ? "live" : "killed"}
            onClick={() => api<Switches>("/api/switch", { path: p, on: !state.switches[p] })
              .then(onChange).catch((e: Error) => setError(e.message))}>
            {state.switches[p] ? "On: press to stop" : "Stopped: press to resume"}
          </button>
        </div>
      ))}
      {error && <p className="warn">{error}</p>}
    </section>
  );
}

const TABS = ["Merge gate", "Order ticket", "Kill switches"] as const;

function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Merge gate");
  const [error, setError] = useState("");
  useEffect(() => { api<State>("/api/state").then(setState).catch((e: Error) => setError(e.message)); }, []);
  return (
    <main>
      <h1>Money path merge gate</h1>
      <p className="lead">
        Agents write code fast. Before a change to matching, liquidation, funding, fees or signed orders ships in a trading
        app, replay it and see whose money moves. All markets, traders and changes are invented.
      </p>
      <nav>{TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}</nav>
      {error && <p className="warn">{error}</p>}
      {state && <div hidden={tab !== "Merge gate"}><Gate state={state} /></div>}
      {state && tab === "Order ticket" && <Ticket state={state} />}
      {state && tab === "Kill switches" && <KillSwitches state={state} onChange={(s) => setState({ ...state, switches: s })} />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
