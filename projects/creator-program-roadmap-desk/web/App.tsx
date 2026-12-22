import { useCallback, useEffect, useState, type FormEvent } from "react";
import type { Desk, Problem } from "../src/desk";

type Board = { problems: Problem[]; plan: ReturnType<Desk["plan"]>; accounts: ReturnType<Desk["accounts"]> };
type Detail = ReturnType<Desk["detail"]>;

async function call<T>(path: string, data?: unknown): Promise<T> {
  const res = await fetch(path, data === undefined ? undefined : { method: "POST", body: JSON.stringify(data) });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error);
  return json as T;
}

const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");

export function App() {
  const [kind, setKind] = useState("all");
  const [board, setBoard] = useState<Board>();
  const [detail, setDetail] = useState<Detail>();
  const [selected, setSelected] = useState(2);
  const [reason, setReason] = useState("");
  const [error, setError] = useState({ where: "", text: "" });
  const [logged, setLogged] = useState("");

  const load = useCallback(async () => {
    setBoard(await call<Board>(`/api/board?kind=${kind}`));
    setDetail(await call<Detail>(`/api/problems/${selected}`));
  }, [kind, selected]);

  useEffect(() => {
    load().catch((e: Error) => setError({ where: "page", text: e.message }));
  }, [load]);

  const act = async (where: string, path: string, data: unknown) => {
    try {
      await call(path, data);
      setError({ where: "", text: "" });
      await load();
      return true;
    } catch (e) {
      setError({ where, text: (e as Error).message });
      return false;
    }
  };

  const open = (id: number) => {
    setSelected(id);
    setReason("");
    setError({ where: "", text: "" });
    setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" }), 50);
  };

  const alert = (where: string) => error.where === where && <p role="alert">{error.text}</p>;

  const logCall = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const f = new FormData(form);
    const problemId = Number(f.get("problem"));
    setLogged("");
    const ok = await act("call", "/api/calls", { accountId: Number(f.get("account")), problemId, type: f.get("type"), quote: f.get("quote") });
    if (ok) {
      form.reset();
      setLogged("Saved. The ranking and the quotes are updated.");
      setSelected(problemId);
    }
  };

  if (!board) return <main>{alert("page") || <p>Loading…</p>}</main>;
  const { plan } = board;
  const atRiskOpen = board.problems.filter((p) => p.choice === "open").length;

  return (
    <main>
      <header>
        <div>
          <h1>What should ship next for brands and agencies?</h1>
          <p>Seven asks across creator discovery, outreach, affiliate CRM, sample management and analytics. Each one shows what customers said on calls next to what they actually do. Sample data is invented.</p>
        </div>
        <button className="quiet" onClick={async () => { setLogged(""); setReason(""); await act("page", "/api/reset", {}); }}>Reset sample data</button>
      </header>
      {alert("page")}

      <section className="panel">
        <div className="row">
          <h2>Ranked asks</h2>
          <label>Show <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="all">All accounts</option>
            <option value="brand">Brands only</option>
            <option value="agency">Agencies only</option>
          </select></label>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>Ask</th><th>Verdict</th><th>Said it</th><th>Do it by hand</th><th>Hours lost a week</th><th>Revenue at risk</th><th>Weeks</th><th>Score</th><th>Decision</th></tr></thead>
            <tbody>
              {board.problems.map((p) => (
                <tr key={p.id} className={p.id === selected ? "selected" : ""}>
                  <td className="ask"><button className="link" onClick={() => open(p.id)}>{p.title}</button><small>{p.area}</small></td>
                  <td><span className={`badge ${slug(p.verdict)}`}>{p.verdict}</span></td>
                  <td>{p.asked}</td><td>{p.doing}</td><td>{p.hours}</td><td>{money(p.atRisk)}</td><td>{p.weeks}</td><td>{p.score}</td>
                  <td>{p.choice === "open" ? "Open" : p.choice === "ship" ? "Ship" : "Not now"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">Score is hours lost a week plus thousands of dollars at risk, divided by engineer-weeks. Requests that usage does not back sort last. Revenue at risk counts accounts that asked and are renewing, churned or a lost deal.</p>
      </section>

      <div className="grid">
        {detail && (
          <section className="panel" id="detail">
            <h2>{detail.problem.title}</h2>
            <p><span className={`badge ${slug(detail.problem.verdict)}`}>{detail.problem.verdict}</span> {detail.problem.why}</p>
            <p><strong>What they do today:</strong> {detail.problem.workaround}.</p>
            <h3>From calls (all accounts)</h3>
            <ul>
              {detail.calls.map((c) => (
                <li key={c.id}>“{c.quote}”<small>{c.account} · {c.kind} · {c.type} call · {c.status}</small></li>
              ))}
            </ul>
            <label htmlFor="reason">Reason (needed to say no)</label>
            <textarea id="reason" rows={3} maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
            <div className="buttons">
              <button onClick={() => act("decide", `/api/problems/${selected}/decision`, { choice: "ship", reason })}>Ship it</button>
              <button onClick={() => act("decide", `/api/problems/${selected}/decision`, { choice: "not now", reason })}>Not now</button>
              {detail.problem.choice !== "open" && <button className="quiet" onClick={() => act("decide", `/api/problems/${selected}/decision`, { choice: "open" })}>Reopen</button>}
            </div>
            {alert("decide")}
            {detail.note && (<><h3>Draft note to the accounts that asked (not sent)</h3><pre>{detail.note}</pre></>)}
          </section>
        )}

        <div>
          <section className="panel">
            <h2>This cycle</h2>
            <p><strong>{plan.used} of {plan.capacity}</strong> engineer-weeks used · {atRiskOpen} still open in this view</p>
            <meter min={0} max={plan.capacity} value={plan.used} />
            <h3>Shipping</h3>
            {plan.shipping.length ? <ul>{plan.shipping.map((p) => <li key={p.id}>{p.title}<small>{p.weeks} weeks{p.reason && ` · ${p.reason}`}</small></li>)}</ul> : <p>Nothing yet.</p>}
            <h3>Not doing, and why</h3>
            {plan.refused.length ? <ul>{plan.refused.map((p) => <li key={p.id}>{p.title}<small>{p.reason}</small></li>)}</ul> : <p>Nothing yet.</p>}
          </section>

          <section className="panel">
            <h2>Log a call</h2>
            <form onSubmit={logCall}>
              <label>Account <select name="account">{board.accounts.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.kind})</option>)}</select></label>
              <label>Call <select name="type"><option value="weekly">Weekly</option><option value="onboarding">Onboarding</option><option value="churn">Churn</option><option value="sales">Sales</option></select></label>
              <label>Ask <select name="problem">{[...board.problems].sort((a, b) => a.id - b.id).map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
              <label>What they said <textarea name="quote" rows={2} maxLength={300} /></label>
              <button>Save call</button>
            </form>
            {alert("call")}
            {logged && <p role="status">{logged}</p>}
          </section>
        </div>
      </div>
    </main>
  );
}
