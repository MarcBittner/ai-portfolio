import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { type Board, call, type Detail, type Report } from "./api";
import { money, statusLabel } from "./format";
import "./style.css";

function App() {
  const [board, setBoard] = useState<Board>();
  const [detail, setDetail] = useState<Detail>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const load = async () => setBoard(await call<Board>("board"));
  useEffect(() => void run(load), []);

  if (!board) return <main><p>{error || "Loading the claim desk"}</p></main>;
  const t = board.totals;
  const open = (id: number) =>
    run(async () => {
      setDetail(await call<Detail>(`claims/${id}`));
      setTimeout(() => document.getElementById("claim")?.scrollIntoView({ behavior: "smooth" }));
    });

  return (
    <main>
      <header>
        <div>
          <h1>Claim intake and reserve desk</h1>
          <p>First notice of loss to a reserved, assigned claim, for a third-party administrator. All data is invented.</p>
        </div>
        <div className="actions">
          <button disabled={busy || t.waiting === 0} onClick={() => run(async () => setBoard(await call<Board>("intake", "POST")))}>
            Process {t.waiting} new loss reports
          </button>
          <button className="quiet" disabled={busy} onClick={() => run(async () => { setDetail(undefined); setBoard(await call<Board>("reset", "POST")); })}>
            Reset sample data
          </button>
        </div>
      </header>
      {error && !detail && <p className="error" role="alert">{error}</p>}
      <section className="stats">
        <Stat label="Reports waiting" value={t.waiting} />
        <Stat label="Claims opened" value={t.opened} />
        <Stat label="Need a person" value={t.held} />
        <Stat label="Reserves" value={money(t.reserve_cents)} />
        <Stat label="Paid" value={money(t.paid_cents)} />
      </section>

      <section>
        <h2>Loss reports</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Report as received</th><th>Result</th></tr></thead>
            <tbody>
              {[...board.reports]
                .sort((a, b) => Number(b.status === "held") - Number(a.status === "held") || a.id - b.id)
                .map((r) => (
                  <ReportRow key={r.id} report={r} busy={busy}
                    onRerun={(body) => run(async () => setBoard(await call<Board>(`reports/${r.id}`, "PATCH", { body })))} />
                ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Claims</h2>
        {board.claims.length === 0 ? <p className="muted">No claims yet. Process the new loss reports.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Claim</th><th>Insured</th><th>Adjuster</th><th className="num">Reserve</th><th className="num">Paid</th><th>Next diary</th></tr></thead>
              <tbody>
                {board.claims.map((c) => (
                  <tr key={c.id} className={detail?.id === c.id ? "selected" : ""}>
                    <td><button className="link" onClick={() => open(c.id)}>{c.number}</button>{c.needs_approval && <span className="tag warn">approval needed</span>}</td>
                    <td>{c.holder} <span className="muted">{c.state}, {c.peril}</span></td>
                    <td>{c.adjuster}</td>
                    <td className="num">{money(c.reserve_cents)}</td>
                    <td className="num">{money(c.paid_cents)}</td>
                    <td>{c.next_task ? `${c.next_task}, ${c.next_due}` : "none open"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {detail && (
        <ClaimPanel key={detail.id} claim={detail} busy={busy}
          act={(path, body) => run(async () => {
            try {
              setDetail(await call<Detail>(path, "POST", body));
            } catch (e) {
              setDetail(await call<Detail>(`claims/${detail.id}`));
              throw e;
            }
            await load();
          })}
          error={error} />
      )}
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return <div className="stat"><span>{label}</span><strong>{value}</strong></div>;
}

function ReportRow({ report, busy, onRerun }: { report: Report; busy: boolean; onRerun: (body: string) => void }) {
  const [body, setBody] = useState(report.body);
  useEffect(() => setBody(report.body), [report.body]);
  const held = report.status === "held";
  return (
    <tr>
      <td>
        <span className="muted">{report.channel}</span>
        {held
          ? <textarea aria-label={`Report ${report.id} text`} rows={4} value={body} onChange={(e) => setBody(e.target.value)} />
          : <pre>{report.body.trim()}</pre>}
      </td>
      <td>
        <span className={`tag ${held ? "warn" : report.status === "opened" ? "ok" : ""}`}>{statusLabel(report.status)}</span>
        {report.claim && <strong> {report.claim}</strong>}
        {held && <><p>{report.reason}</p><button disabled={busy} onClick={() => onRerun(body)}>Run intake again</button></>}
      </td>
    </tr>
  );
}

function ClaimPanel({ claim, busy, act, error }: { claim: Detail; busy: boolean; act: (path: string, body?: unknown) => void; error: string }) {
  const [actorId, setActorId] = useState(claim.adjuster_id);
  const [amount, setAmount] = useState("12000");
  const [payee, setPayee] = useState("Northside Restoration");
  // One key per form submission, renewed once a payment lands, so a double click pays once.
  const [key, setKey] = useState<string>(() => String(Date.now()) + Math.random());
  useEffect(() => setKey(String(Date.now()) + Math.random()), [claim.payments.length]);
  const actor = claim.actors.find((a) => a.id === actorId)!;

  return (
    <section id="claim" className="panel">
      <h2>{claim.number}: {claim.holder}</h2>
      <p>
        Policy {claim.policy}. Estimate {money(claim.estimate_cents)}, deductible {money(claim.deductible_cents)},
        reserve {money(claim.reserve_cents)}. <strong>{money(claim.available_cents)} left to pay.</strong>
      </p>
      <div className="cols">
        <div>
          <h3>Payment</h3>
          <form onSubmit={(e) => { e.preventDefault(); act(`claims/${claim.id}/payments`, { actor_id: actorId, amount, payee, request_key: key }); }}>
            <label>Acting as
              <select value={actorId} onChange={(e) => setActorId(Number(e.target.value))}>
                {claim.actors.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select>
            </label>
            <label>Amount in dollars<input value={amount} inputMode="decimal" onChange={(e) => setAmount(e.target.value)} /></label>
            <label>Payee<input value={payee} onChange={(e) => setPayee(e.target.value)} /></label>
            <button disabled={busy}>Request payment</button>
            <span className="muted">{actor.name} can issue up to {money(actor.authority_cents)}.</span>
          </form>
          {error && <p className="error" role="alert">{error}</p>}
          {claim.payments.map((p) => (
            <div className="row" key={p.id}>
              <span>{money(p.amount_cents)} to {p.payee}, asked by {p.requested_by}{p.approved_by && `, approved by ${p.approved_by}`}</span>
              <span className={`tag ${p.status === "issued" ? "ok" : "warn"}`}>{statusLabel(p.status)}</span>
              {p.status === "pending_approval" && <button disabled={busy} onClick={() => act(`payments/${p.id}/approve`, { actor_id: actorId })}>Approve</button>}
            </div>
          ))}
        </div>
        <div>
          <h3>Diary</h3>
          {claim.diaries.map((d) => (
            <div className="row" key={d.id}>
              <span className={d.done ? "done" : ""}>{d.task}, due {d.due_on}</span>
              {!d.done && <button className="quiet" disabled={busy} onClick={() => act(`diaries/${d.id}/complete`)}>Done</button>}
            </div>
          ))}
          <h3>File history</h3>
          <ol>{claim.events.map((e, i) => <li key={i}>{e}</li>)}</ol>
        </div>
      </div>
    </section>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
