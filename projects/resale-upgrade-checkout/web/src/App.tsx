import { useCallback, useEffect, useState } from "react";
import { call, newKey, Listing, Offer, Result, Rush, State } from "./api";
import { tone, usd } from "./format";

const SCENARIOS = [
  ["Normal", "Everything works"],
  ["SoldElsewhere", "Seat already sold on another marketplace"],
  ["PriceChanged", "Partner changes the price"],
  ["CardDeclined", "Card is declined"],
  ["ConfirmTimeoutBooked", "Partner times out, but did book"],
  ["ConfirmTimeoutNotBooked", "Partner times out, never booked"],
];

const TABS = ["Buy a seat", "Upgrade my seat", "On-sale rush"] as const;

export default function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  const [state, setState] = useState<State>();
  const [scenario, setScenario] = useState("Normal");
  const [twice, setTwice] = useState(false);
  const [hours, setHours] = useState(48);
  const [notice, setNotice] = useState<{ text: string; status: string }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => setState(await call<State>(`/api/state?hours=${hours}`)), [hours]);

  useEffect(() => {
    load().catch((e) => setError(String(e)));
  }, [load]);

  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
      await load();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  const order = (path: string, body: object) =>
    act(async () => {
      const key = newKey();
      const send = () => call<Result>(path, { ...body, idempotencyKey: key, scenario });
      const [first, second] = await Promise.all(twice ? [send(), send()] : [send()]);
      const extra = second ? " The request was sent twice; one order was created." : "";
      setNotice({ text: `${first.order.id}: ${first.order.status}. ${first.order.message}${extra}`, status: first.order.status });
    });

  const buy = (l: Listing) => order("/api/checkout", { listingId: l.id, expectedPriceCents: l.priceCents });
  const upgrade = (o: Offer) => order("/api/upgrade", { seatKey: o.seatKey, expectedPriceCents: o.upgradeCents, hoursToShow: hours });

  return (
    <main>
      <header>
        <h1>Resale, upgrade and marketplace checkout desk</h1>
        <p>
          One show, with seats from the box office, fan resale and two partner resale marketplaces. Break a partner or a card and check that
          no seat is sold twice and no fan pays for nothing. All events, partners and money are invented.
        </p>
      </header>

      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => { setTab(t); setNotice(undefined); }}>
            {t}
          </button>
        ))}
        <button className="tab reset" onClick={() => act(async () => { await call("/api/reset", {}); setNotice(undefined); })}>
          Start over
        </button>
      </nav>

      {error && <p className="notice bad">{error}</p>}
      {!state ? (
        <p>Loading the show...</p>
      ) : (
        <>
          {tab !== "On-sale rush" && (
            <section className="controls">
              <label>
                What goes wrong
                <select value={scenario} onChange={(e) => setScenario(e.target.value)}>
                  {SCENARIOS.map(([v, text]) => (
                    <option key={v} value={v}>{text}</option>
                  ))}
                </select>
              </label>
              <label className="check">
                <input type="checkbox" checked={twice} onChange={(e) => setTwice(e.target.checked)} /> Fan double-clicks
              </label>
              {notice && <p className={`notice ${tone(notice.status)}`} role="status">{notice.text}</p>}
            </section>
          )}

          <div className="layout">
            <div>
              {tab === "Buy a seat" && <Buy state={state} busy={busy} buy={buy} />}
              {tab === "Upgrade my seat" && <Upgrade state={state} busy={busy} hours={hours} setHours={setHours} upgrade={upgrade} />}
              {tab === "On-sale rush" && <OnSale />}
            </div>
            {tab !== "On-sale rush" && (
              <aside>
                <SafetyChecks state={state} />
                <Orders state={state} busy={busy} reconcile={(id) => act(async () => {
                  const r = await call<Result>(`/api/orders/${id}/reconcile`, undefined, "POST");
                  setNotice({ text: `${r.order.id}: ${r.order.status}. ${r.order.message}`, status: r.order.status });
                })} />
              </aside>
            )}
          </div>
        </>
      )}
    </main>
  );
}

function Buy({ state, busy, buy }: { state: State; busy: boolean; buy: (l: Listing) => void }) {
  return (
    <>
      <section>
        <h2>Marketplace: one listing per seat</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Seat</th><th>Area</th><th>Seller</th><th className="num">All-in price</th><th></th></tr></thead>
            <tbody>
              {state.listings.map((l) => (
                <tr key={l.id}>
                  <td>{l.seatKey}</td><td>{l.zone}</td><td>{l.source}</td><td className="num">{usd(l.priceCents)}</td>
                  <td><button disabled={busy} onClick={() => buy(l)} aria-label={`Buy ${l.seatKey}`}>Buy</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Partner records kept off sale ({state.rejected.length})</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Feed</th><th>Why</th><th>Record as received</th></tr></thead>
            <tbody>
              {state.rejected.map((r, i) => (
                <tr key={i}><td>{r.source}</td><td>{r.reason}</td><td><code>{r.raw}</code></td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Upgrade({ state, busy, hours, setHours, upgrade }: {
  state: State; busy: boolean; hours: number; setHours: (h: number) => void; upgrade: (o: Offer) => void;
}) {
  return (
    <section>
      <h2>Your ticket: seat {state.ticket.seatKey}, {state.ticket.zone}</h2>
      <p>You paid {usd(state.ticket.paidCents)}. Offers below come from unsold box-office seats in a better area.</p>
      <label>
        Time until the show
        <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
          <option value={48}>2 days</option>
          <option value={12}>12 hours</option>
          <option value={1}>1 hour</option>
        </select>
      </label>
      {state.offers.length === 0 ? (
        <p>No better seat is unsold right now.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead><tr><th>Move to</th><th>Area</th><th className="num">Seat value now</th><th className="num">Your credit</th><th className="num">You pay</th><th></th></tr></thead>
            <tbody>
              {state.offers.map((o) => (
                <tr key={o.seatKey}>
                  <td>{o.seatKey}</td><td>{o.zone}</td>
                  <td className="num" title={`demand x${o.demandFactor}, time x${o.timeFactor}`}>
                    {usd(o.currentValueCents)}<small>demand x{o.demandFactor}, time x{o.timeFactor}</small>
                  </td>
                  <td className="num">{usd(o.creditCents)}</td><td className="num"><strong>{usd(o.upgradeCents)}</strong></td>
                  <td><button disabled={busy} onClick={() => upgrade(o)} aria-label={`Upgrade to ${o.seatKey}`}>Upgrade</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function SafetyChecks({ state }: { state: State }) {
  const c = state.checks;
  const rows: [string, string, boolean][] = [
    ["Seats sold twice", String(c.seatsSoldTwice), c.seatsSoldTwice === 0],
    ["Money taken with no ticket", usd(c.capturedWithoutSeatCents), c.capturedWithoutSeatCents === 0],
    ["Seats held, not yet settled", String(c.openHolds), c.openHolds === 0],
    ["Orders waiting on a partner", String(c.awaitingReconcile), c.awaitingReconcile === 0],
  ];
  return (
    <section>
      <h2>Money and inventory checks</h2>
      <ul className="checks">
        {rows.map(([label, value, ok]) => (
          <li key={label}><span>{label}</span><b className={ok ? "good" : "wait"}>{value}</b></li>
        ))}
      </ul>
    </section>
  );
}

function Orders({ state, busy, reconcile }: { state: State; busy: boolean; reconcile: (id: string) => void }) {
  return (
    <section>
      <h2>Order timeline</h2>
      {state.orders.length === 0 && <p>No orders yet. Each purchase or upgrade shows every step here.</p>}
      {state.orders.map((o) => (
        <article key={o.id}>
          <h3>{o.id} · {o.kind} {o.seatKey} <span className={`badge ${tone(o.status)}`}>{o.status}</span></h3>
          <ol>
            {o.steps.map((s, i) => (
              <li key={i} className={tone(s.outcome)}><time>{s.at}</time> {s.text}</li>
            ))}
          </ol>
          {o.status === "pending" && <button disabled={busy} onClick={() => reconcile(o.id)}>Reconcile with partner</button>}
        </article>
      ))}
    </section>
  );
}

function OnSale() {
  const [hold, setHold] = useState(true);
  const [runs, setRuns] = useState<(Rush & { hold: boolean })[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setBusy(true);
    setError("");
    try {
      const r = await call<Rush>("/api/rush", { buyers: 500, seats: 40, holdSeats: hold });
      setRuns((all) => [{ ...r, hold }, ...all]);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>500 fans, 40 seats, at the same moment</h2>
      <p>Every eleventh card is declined and every seventh fan clicks twice. Turn the seat hold off to see the oversell it prevents.</p>
      <div className="row">
        <label className="check"><input type="checkbox" checked={hold} onChange={(e) => setHold(e.target.checked)} /> Hold the seat before charging</label>
        <button disabled={busy} onClick={run}>Run on-sale</button>
      </div>
      {error && <p className="notice bad">{error}</p>}
      {runs.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Seat hold</th><th className="num">Tickets issued</th><th className="num">Seats</th><th className="num">Seats sold twice</th><th className="num">Cards declined</th><th className="num">Too late</th><th className="num">Double clicks absorbed</th></tr></thead>
            <tbody>
              {runs.map((r, i) => (
                <tr key={runs.length - i}>
                  <td>{r.hold ? "On" : "Off"}</td><td className="num">{r.ticketsIssued}</td><td className="num">{r.seats}</td>
                  <td className="num"><b className={r.seatsSoldTwice ? "bad" : "good"}>{r.seatsSoldTwice}</b></td>
                  <td className="num">{r.declined}</td><td className="num">{r.tooLate}</td><td className="num">{r.hold ? r.doubleClicksAbsorbed : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
