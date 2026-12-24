import { useState } from "react";
import { call, type Check, type Checkout as Answer, type Limits, type Offer } from "./api";
import { CHANGES, money } from "./view";

export function Checkout({ offer, check, limits, busy, goOn }: { offer: Offer; check: Check; limits: Limits; busy: boolean; goOn: (live: string) => void }) {
  const [got, setGot] = useState<{ label: string; live: string; answer: Answer } | null>(null);
  const [error, setError] = useState("");
  const [wait, setWait] = useState(false);
  const go = async (c: (typeof CHANGES)[0]) => {
    setWait(true); setError("");
    const live = c.apply(offer.text, check);
    try { setGot({ label: c.label, live, answer: await call<Answer>("checkout", { limits, approved: offer.text, live }) }); }
    catch (e) { setError((e as Error).message); } finally { setWait(false); }
  };
  return (
    <section className="panel"><h2>3. At the checkout</h2>
      <p>A seller's page can change between the choice and the payment, so the agent reads {offer.name} once more. What has changed by then?</p>
      <div className="row">{CHANGES.map((c) => <button key={c.label} aria-pressed={got?.label === c.label} disabled={wait || busy} onClick={() => go(c)}>{c.label}</button>)}</div>
      {error && <p className="error" role="alert">{error}</p>}
      {got && <div className={`end ${got.answer.decision === "pay" ? "go" : "stop"}`} role="status">
        <h3>{got.answer.decision === "pay" ? `Paid ${money(got.answer.check.total!.usd)}` : "Stopped. Nothing was paid."}</h3>
        {got.answer.changes.map((c) => <p key={c}>{c}</p>)}
        {got.answer.decision === "pay" ? <p>All conditions still hold. No real order was placed.</p>
          : <button disabled={busy} onClick={() => goOn(got.live)}>Let the agent keep looking</button>}
      </div>}
    </section>
  );
}
