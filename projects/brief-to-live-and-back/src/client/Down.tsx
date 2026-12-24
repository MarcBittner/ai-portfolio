import { useState } from "react";
import { cash } from "../shared/brief";
import type { OrderView } from "../shared/types";
import type { Act } from "./App";
import type { Answer } from "./api";
import { Orders, SystemCards } from "./Systems";

export function Down({ d, act, busy }: { d: Answer; act: Act; busy: string }) {
  const { idea, receipt: r } = d;
  if (!r) return null;
  const failed = d.orders.filter((o) => o.state === "refund failed").length;
  const waiting = Object.values(d.systems).reduce((n, s) => n + s.waiting, 0);
  const done = idea.state === "closed";
  const pay = idea.settings.charge;
  const owed = idea.facts.price === null ? "" : cash(idea.facts.price, idea.facts.sign);
  return (
    <>
      <h1>{done ? "Gone, and nobody is owed anything." : failed ? `${failed === 1 ? "One person is" : `${failed} people are`} still owed money.` : "Taking it down."}</h1>
      <p className="intro">
        {done ? "The page says the idea has ended. What is left is below."
          : failed ? "The bank sent the refund back because the card is closed. Their details stay until you have paid them another way."
          : `${waiting} ${waiting === 1 ? "step waits" : "steps wait"} for a system to answer. This goes on by itself, also after a restart.`}
      </p>
      {d.orders.filter((o) => o.state === "refund failed").map((o) => <PayBack key={o.id} o={o} owed={owed} act={act} busy={busy} />)}
      <dl className="receipt">
        {pay === "now" && <div><dt>Refunds sent</dt><dd>{r.refunded}</dd></div>}
        {pay === "ship" && <div><dt>Cards let go</dt><dd>{r.released}</dd></div>}
        {(failed > 0 || r.byHand > 0) && <div><dt>Paid back by hand</dt><dd>{r.byHand}</dd></div>}
        <div><dt>Told by email</dt><dd>{r.told}</dd></div>
        <div><dt>Orders with details erased</dt><dd>{r.erased}</dd></div>
        <div><dt>Orders with details still here</dt><dd className={r.personalLeft ? "bad" : ""}>{r.personalLeft}</dd></div>
        <div><dt>Asked to hear more, in the CRM</dt><dd>{r.stayed}</dd></div>
      </dl>
      <section>
        <h2>Orders</h2>
        <Orders d={d} />
      </section>
      <section>
        <h2>What each system still holds</h2>
        <p className="fine">
          {pay !== "none" && "The card processor keeps its own payment records. "}
          {done ? "The key behind the warehouse codes is destroyed, so they can no longer be matched to an address." : "The key behind the warehouse codes is destroyed when the last order is settled."}
        </p>
        <SystemCards d={d} act={act} />
      </section>
      {done && <div className="launch"><button className="main" disabled={!!busy} onClick={() => act("next")}>Start the next idea</button><p className="fine">The people who asked to hear more are still in the CRM.</p></div>}
    </>
  );
}

function PayBack({ o, owed, act, busy }: { o: OrderView; owed: string; act: Act; busy: string }) {
  const [ref, setRef] = useState("");
  return (
    <form className="answers owed" onSubmit={(e) => { e.preventDefault(); if (ref.trim()) void act("settle", { order: o.id, reference: ref }); }}>
      <p>{o.name} is owed <b>{owed}</b>. Pay it another way, then note the reference.</p>
      <input aria-label={`Payment reference for ${o.name}`} placeholder="Payment reference" value={ref} maxLength={80} onChange={(e) => setRef(e.target.value)} />
      <button disabled={!ref.trim() || !!busy}>Paid another way</button>
    </form>
  );
}
