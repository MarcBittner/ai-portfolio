import { useState } from "react";
import { Result } from "./App";
import type { Answer, Event, Live } from "./types";
import { count, freeId, money } from "./view";

type Props = { now: Answer; busy: boolean; act: (e: Event) => Promise<boolean>; send: (row: Record<string, unknown>) => Promise<boolean> };

const START = { requested_on: "2026-12-10", customer: "Your Customer", plan: "team", customer_months: "18", unpaid_invoices: "0",
  order_id: "SO-9001", item: "hardware", ordered_on: "2026-11-20", delivered_on: "2026-11-24", amount: "80" };
const LABELS: Record<keyof typeof START, string> = { requested_on: "Requested on", customer: "Customer", plan: "Plan", customer_months: "Customer for (months)",
  unpaid_invoices: "Unpaid invoices", order_id: "Order", item: "For", ordered_on: "Ordered on", delivered_on: "Delivered on", amount: "Amount in $" };
const LISTS: Record<string, string[]> = { plan: ["starter", "team", "enterprise"], item: ["software", "hardware", "shipping", "gift card"] };

export function LiveSection({ now, busy, act, send }: Props) {
  const d = now.desk;
  const [form, setForm] = useState(START);
  const live = [...d.live].sort((a, b) => Number(Boolean(a.who)) - Number(Boolean(b.who)));
  const last = d.versions.at(-1);
  const held = d.live.filter((x) => !x.who).length;
  return (
    <section id="live">
      <h2>New requests, decided by the launched version</h2>
      {!last ? <p className="quiet">Nothing is launched yet. Launch version 1 and new requests arrive here.</p> : (
        <>
          <p><b>Version {last.n}</b> is live. {d.live.length > 0 && <>{d.live.length - held} decided, {held} held.</>}{" "}
            {last.released.length > 0 && <>Launching it released {last.released.join(", ")}.</>}{" "}
            {last.n > 1 && (last.differ.length > 0
              ? <span className="warn">{count(last.differ.length, "earlier decision")} would differ now: {last.differ.join(", ")}. They were not changed.</span>
              : <>No earlier decision would differ.</>)}</p>
          {live.length > 0 && (
            <div className="scroll"><table>
              <thead><tr><th>Request</th><th>Customer</th><th>For</th><th className="num">Amount</th><th className="num">Ordered / delivered</th><th>Result</th><th>Why</th></tr></thead>
              <tbody>{live.map((x) => (
                <tr key={x.row.id} className={x.who ? "" : "held"}>
                  <td>{x.row.id}<small>{x.row.requested_on}</small></td>
                  <td>{x.row.customer}<small>{x.row.plan}, {count(x.row.customer_months, "month")}, {x.row.unpaid_invoices} unpaid</small></td>
                  <td>{x.row.item}</td><td className="num">{money(x.row.amount)}</td>
                  <td className="num" data-l="Ordered / delivered">{x.row.days_since_order} / {x.row.days_since_delivery} days ago</td>
                  <td>{x.outcome ? <Result d={d} value={x.outcome} /> : <span className="either">Held</span>}
                    <small>{x.who === "person" ? "by you" : `version ${x.version}`}</small></td>
                  <td><Why x={x} {...{ d, busy, act }} /></td>
                </tr>))}</tbody>
            </table></div>
          )}
          <details>
            <summary>Send a request of your own</summary>
            <form className="own" onSubmit={(e) => { e.preventDefault(); void send({ id: freeId(d), ...form }); }}>
              {(Object.keys(START) as (keyof typeof START)[]).map((k) => (
                <label key={k}>{LABELS[k]}
                  {LISTS[k] ? <select value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}>{LISTS[k].map((v) => <option key={v}>{v}</option>)}</select>
                    : <input required maxLength={60} type={k.endsWith("_on") ? "date" : "text"} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />}
                </label>))}
              <button disabled={busy}>Send the request</button>
            </form>
            <p className="quiet">Other systems send the same fields as JSON to <code>POST /api/desks/{now.id}/requests</code>. The same id sent twice is decided once.</p>
          </details>
        </>
      )}
    </section>
  );
}

function Why({ x, d, busy, act }: { x: Live; d: Answer["desk"]; busy: boolean; act: Props["act"] }) {
  const [pick, setPick] = useState(x.possible[0]);
  if (x.who) {
    return <>{x.who === "person" ? "Decided by hand." : x.because.join(" / ")}
      {x.would_now && <small className="warn">The live version would say: {x.would_now.map((o) => d.outcomes[o]).join(" or ")}</small>}</>;
  }
  return (
    <>
      {x.possible.length === Object.keys(d.outcomes).length ? "Any result is possible." : <>{x.possible.map((o) => d.outcomes[o]).join(" or ")}.</>} Waits for:
      {x.questions.map((q) => <small key={q.id}>{q.title}{q.id.startsWith("order:") && ` ${q.quotes.join(" / ")}`}{q.answered && <b> Answered, goes live with the next launch.</b>}</small>)}
      <span className="byhand"><select aria-label={`Result for ${x.row.id}`} value={pick} onChange={(e) => setPick(e.target.value)}>{Object.entries(d.outcomes).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
        <button disabled={busy} onClick={() => act({ kind: "decide", id: x.row.id, outcome: pick })}>Decide by hand</button></span>
    </>
  );
}
