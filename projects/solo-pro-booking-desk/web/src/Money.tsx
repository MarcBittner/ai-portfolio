import { useEffect, useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Home, Offer } from "./types";
import { money } from "./view";

const STATE: Record<string, string> = { paid: "Paid", held: "Held", refunded: "Refunded", blocked: "Blocked" };

export function Money({ home, act, busy, tick }: { home: Home; act: Act; busy: boolean; tick: number }) {
  const [offer, setOffer] = useState<Offer | null>(null);
  const [disputes, setDisputes] = useState(0);
  const [drop, setDrop] = useState(0);
  const m = home.money;

  useEffect(() => {
    call<Offer>(`/api/advance?extra_disputes=${disputes}&drop_pct=${drop}`).then(setOffer).catch(() => setOffer(null));
  }, [disputes, drop, tick]);

  return (
    <>
      <h2>Card payments today</h2>
      <ul className="list">
        {home.payments.map((p) => (
          <li key={p.id}>
            <div>
              <strong>{money(p.cents)} · {p.client}</strong>
              <small>{p.card_label} · risk {p.risk} of 100{p.reasons.length ? `: ${p.reasons.join("; ")}` : ""}</small>
            </div>
            <span className="actions">
              <span className={`tag ${p.status}`}>{STATE[p.status] ?? p.status}</span>
              {p.status === "held" && (
                <>
                  <button disabled={busy} onClick={() => act(async () => {
                    await call(`/api/payments/${p.id}/release`, {});
                    return "Released to your balance.";
                  })}>Release</button>
                  <button className="quiet" disabled={busy} onClick={() => act(async () => {
                    await call(`/api/payments/${p.id}/refund`, {});
                    return "Refunded to the client.";
                  })}>Refund</button>
                </>
              )}
              {p.status !== "blocked" && (
                <button className="quiet" disabled={busy} onClick={() => act(async () => {
                  const r = await call<{ deliveries: number; unchanged: boolean }>(`/api/payments/${p.id}/redeliver`, {});
                  return `Stripe-style webhook delivered ${r.deliveries} times. Ledger ${r.unchanged ? "unchanged: no double payment" : "changed"}.`;
                })}>Resend webhook</button>
              )}
            </span>
          </li>
        ))}
        {!home.payments.length && <li>No card charges yet. Press Charge on the Today tab.</li>}
      </ul>

      <section className="card">
        <h2>Cash advance</h2>
        {offer?.taken ? (
          <>
            <p className="price">
              <strong>{money(offer.taken.owed - offer.taken.repaid)}</strong> left to repay of {money(offer.taken.owed)}
            </p>
            <progress max={offer.taken.owed} value={offer.taken.repaid} />
            <p>{offer.taken.holdback_pct}% of each card sale pays it back. No monthly bill.</p>
          </>
        ) : offer && (
          <>
            <p className="price">
              {offer.offer ? <><strong>{money(offer.offer)}</strong> for a {money(offer.fee)} fee, repaid from {offer.holdback_pct}% of each sale</>
                : <strong>No offer right now</strong>}
            </p>
            {offer.note && <p>{offer.note}</p>}
            <ul className="checks">
              {offer.checks.map((c) => <li key={c.label} className={c.ok ? "ok" : "no"}>{c.ok ? "✓" : "✗"} {c.label}: <b>{c.value}</b></li>)}
            </ul>
            <div className="row">
              <label>What if I had more disputes
                <select value={disputes} onChange={(e) => setDisputes(Number(e.target.value))}>
                  {[0, 2, 5].map((n) => <option key={n} value={n}>{n} more</option>)}
                </select>
              </label>
              <label>What if sales dropped
                <select value={drop} onChange={(e) => setDrop(Number(e.target.value))}>
                  {[0, 30, 70].map((n) => <option key={n} value={n}>{n}%</option>)}
                </select>
              </label>
            </div>
            <button disabled={busy || !offer.offer || disputes > 0 || drop > 0} onClick={() => act(async () => {
              await call("/api/advance/accept", {});
              return "Advance accepted. The next card sale starts repaying it.";
            })}>Take the advance</button>
          </>
        )}
      </section>

      <h2>Ledger</h2>
      <dl className="ledger">
        <dt>Your balance</dt><dd>{money(m.you)}</dd>
        <dt>Held for review</dt><dd>{money(m.held)}</dd>
        <dt>Card fees</dt><dd>{money(m.fee)}</dd>
        <dt>Repaid to advance</dt><dd>{money(m.advance)}</dd>
        <dt>Books balance to the cent</dt><dd>{m.balanced ? "Yes" : "NO"}</dd>
      </dl>
    </>
  );
}
