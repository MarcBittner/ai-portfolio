import { useState } from "react";
import type { Click, Outcome } from "../core/attribution.js";
import type { Arm, compare, offline, Verdict } from "../core/experiment.js";
import type { Variant } from "../core/search.js";

export type Experiment = {
  planned: number; batch: number; p95Ms: number;
  arms: Record<Variant, Arm>;
  clicks: ReturnType<typeof compare> | null;
  orders: ReturnType<typeof compare> | null;
  verdict: Verdict | null;
  offline: Record<Variant, ReturnType<typeof offline>>;
};
export type LedgerView = { clicks: Click[]; outcomes: Outcome[] };

const pct = (x: number) => `${(100 * x).toFixed(1)}%`;

export function ExperimentPanel({ data, onRun, busy }: { data: Experiment; onRun: () => void; busy: boolean }) {
  const [detail, setDetail] = useState(false);
  const { arms, offline: off, clicks, orders, verdict } = data;
  const full = arms.A.sessions >= data.planned * 3;
  const row = (name: string, a: string, b: string, note = "") => (
    <tr key={name}><th scope="row">{name}</th><td>{a}</td><td>{b}</td><td>{note}</td></tr>
  );
  const change = (c: NonNullable<Experiment["clicks"]>) => `${c.lift >= 0 ? "+" : ""}${pct(c.lift)}, p ${c.pValue < 0.001 ? "< 0.001" : `= ${c.pValue.toFixed(3)}`}`;
  return (
    <section>
      <h2>Should version B ship?</h2>
      <p className={`verdict ${verdict?.call === "Ship B" ? "ship" : verdict?.call === "Stop B" ? "stop" : "wait"}`}>
        {verdict ? <><strong>{verdict.call}.</strong> {verdict.reason}</> : <>No shoppers yet. Press <strong>Send {data.batch} shoppers per arm</strong>.</>}
      </p>
      <button onClick={onRun} disabled={busy || full}>Send {data.batch} shoppers per arm</button>
      <span className="note"> {arms.A.sessions} of {data.planned} planned per arm{full ? ". Sample full." : ""}</span>
      <div className="scroll">
        <table>
          <thead><tr><th>Live test (simulated)</th><th>A: keyword</th><th>B: hybrid + personal</th><th>Change</th></tr></thead>
          <tbody>
            {row("Shoppers", String(arms.A.sessions), String(arms.B.sessions))}
            {row("Click rate", clicks ? pct(clicks.a) : "-", clicks ? pct(clicks.b) : "-", clicks ? change(clicks) : "")}
            {row("Order rate", orders ? pct(orders.a) : "-", orders ? pct(orders.b) : "-", orders ? change(orders) : "")}
            {row("Commission earned", `$${arms.A.commission.toFixed(0)}`, `$${arms.B.commission.toFixed(0)}`)}
          </tbody>
          <thead><tr><th>Offline, {off.A.rows.length} judged searches</th><th>A</th><th>B</th><th></th></tr></thead>
          <tbody>
            {row("First good result (MRR)", off.A.mrr.toFixed(2), off.B.mrr.toFixed(2), "higher is better")}
            {row("Ranking quality (NDCG@6)", off.A.ndcg.toFixed(2), off.B.ndcg.toFixed(2), "higher is better")}
            {row("Searches with no result", pct(off.A.noResults), pct(off.B.noResults), "lower is better")}
          </tbody>
        </table>
      </div>
      <p className="note">Slowest 5% of rankings took more than {data.p95Ms.toFixed(1)} ms. Limit: 1000 ms.</p>
      <button className="quiet" onClick={() => setDetail(!detail)} aria-expanded={detail}>{detail ? "Hide" : "Show"} each judged search</button>
      {detail ? (
        <div className="scroll">
          <table>
            <thead><tr><th>Search</th><th>Shopper</th><th>NDCG A</th><th>NDCG B</th></tr></thead>
            <tbody>{off.A.rows.map((r, i) => <tr key={r.query}><th scope="row">{r.query}</th><td>{r.shopper}</td><td>{r.ndcg.toFixed(2)}</td><td>{off.B.rows[i].ndcg.toFixed(2)}</td></tr>)}</tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}

export function LedgerPanel({ data, onPostback, message }: { data: LedgerView; onPostback: (clickId: string, day: number) => void; message: string }) {
  const last = data.clicks.at(-1);
  const total = data.outcomes.reduce((n, o) => n + o.commission, 0);
  return (
    <section>
      <h2>Affiliate attribution</h2>
      <p>Each <em>Go to store</em> creates a tracking id. The store reports the order back with it. An order counts once, and only within 7 days.</p>
      <div className="row">
        <button disabled={!last} onClick={() => onPostback(last!.id, 0)}>Send same order again</button>
        <button disabled={!last} onClick={() => onPostback(last!.id, 9)}>Send an order 9 days late</button>
      </div>
      {message ? <p role="status" className="note">{message}</p> : null}
      <p className="note">{data.clicks.length} clicks · ${total.toFixed(2)} commission credited</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Order</th><th>Tracking id</th><th>Version</th><th>Result</th><th>Commission</th></tr></thead>
          <tbody>
            {data.outcomes.length === 0 ? <tr><td colSpan={5}>No store has reported an order yet.</td></tr> : null}
            {[...data.outcomes].reverse().slice(0, 8).map((o, i) => (
              <tr key={i}><td>{o.orderId}</td><td>{o.clickId}</td><td>{o.variant}</td><td className={o.status === "credited" ? "ok" : "no"}>{o.status}</td><td>${o.commission.toFixed(2)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
