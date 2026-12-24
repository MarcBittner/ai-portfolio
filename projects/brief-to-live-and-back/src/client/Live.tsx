import { useState } from "react";
import { cash } from "../shared/brief";
import { MAX_ORDERS } from "../shared/types";
import type { Act } from "./App";
import type { Answer } from "./api";
import { Orders, SystemCards } from "./Systems";

const people = (n: number) => `${n} ${n === 1 ? "person" : "people"}`;

export function Live({ d, act, busy }: { d: Answer; act: Act; busy: string }) {
  const { idea, traffic, plan } = d;
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false);
  const { price, sign, bonus } = idea.facts;
  const full = idea.sold >= MAX_ORDERS;
  const sells = price !== null;
  const wait = Object.values(d.systems).reduce((n, s) => n + s.waiting, 0);
  return (
    <>
      <h1>{idea.facts.name} is live.</h1>
      <p className="figures">
        <span><b>{idea.sold}</b> {sells ? (idea.sold === 1 ? "order" : "orders") : "on the list"}</span>
        {sells && <span><b>{cash(idea.sold * price, sign)}</b> {idea.settings.charge === "now" ? "charged" : "to charge when it ships"}</span>}
        {idea.left !== null && <span><b>{idea.left.toLocaleString("en-US")}</b> left</span>}
        {bonus && <span><b>{idea.bonusLeft?.toLocaleString("en-US")}</b> left with {bonus.what}</span>}
      </p>
      <div className="answers">
        <button className="main" disabled={!!busy || idea.left === 0 || full} onClick={() => act("buyers")}>{busy === "buyers" ? "Sending..." : "Send 60 buyers"}</button>
        <p className="fine" role="status">
          {full ? `This demo stops at ${MAX_ORDERS.toLocaleString("en-US")} orders a page.` : traffic ? `${traffic.people} people pressed the button ${traffic.presses} times: ${traffic.orders} ${sells ? "orders" : "signups"}${traffic.declined && sells ? `, ${traffic.declined} cards declined` : ""}${traffic.soldOut ? `, ${traffic.soldOut} came too late` : ""}. Pressing twice made no second order.`
            : `Invented people use the page. Some press twice${sells ? ", some have a bad card" : ""}. You can order on the page too.`}
        </p>
      </div>
      <section>
        <h2>What each system was sent</h2>
        <p className="fine">{wait ? "Orders go on. What a system missed waits here and is sent once when it answers." : "Take one down, send buyers, and bring it back."}</p>
        <SystemCards d={d} act={act} />
      </section>
      <section>
        <h2>Orders</h2>
        <Orders d={d} />
      </section>
      <section className="drop">
        <h2>It did not land?</h2>
        {!asking ? (
          <button onClick={() => setAsking(true)}>Take this idea down</button>
        ) : plan && (
          <>
            <ul className="plan">
              <li>The page closes at once and says why.</li>
              {plan.refunds > 0 && <li><b>{cash(plan.refundTotal, sign)}</b> goes back in {plan.refunds} {plan.refunds === 1 ? "refund" : "refunds"}. The card fees, <b>{cash(plan.feesLost, sign)}</b> at 2.9% and 30 cents an order, stay with the processor.</li>}
              {plan.releases > 0 && <li><b>{plan.releases}</b> {plan.releases === 1 ? "card is" : "cards are"} let go. Nothing was charged, so there is nothing to refund.</li>}
              {plan.unconfirmed > 0 && <li><b>{plan.unconfirmed}</b> {plan.unconfirmed === 1 ? "payment is" : "payments are"} not confirmed yet. {idea.settings.charge === "now" ? "The money goes back as soon as it is." : "The card is let go as soon as it is."}</li>}
              <li>Everyone who {sells ? "ordered" : "signed up"} gets one email about it.</li>
              <li><b>{people(plan.stay)}</b> asked to hear about later projects and {plan.stay === 1 ? "stays" : "stay"} in the CRM. <b>{people(plan.erase)}</b> {plan.erase === 1 ? "is" : "are"} erased, after {idea.settings.charge === "now" ? "their money is back" : "the email has gone out"}.</li>
            </ul>
            <label>What the page and the email say
              <textarea rows={2} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} placeholder="We decided not to go ahead with this." />
            </label>
            <div className="answers">
              <button className="danger" disabled={!!busy} onClick={() => act("drop", { note })}>{busy === "drop" ? "Taking it down..." : "Take it down now"}</button>
              <button className="quiet" onClick={() => setAsking(false)}>Keep it live</button>
            </div>
          </>
        )}
      </section>
    </>
  );
}
