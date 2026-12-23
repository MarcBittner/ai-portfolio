import { useCallback, useEffect, useState } from "react";
import { type Board, type Deal, get, post, type Status } from "./api";
import { money, newKey, STAGES, tally } from "./view";

const FIELDS = [
  ["price_cents", "Unit price ($)", 42000],
  ["down_cents", "Down payment ($)", 2000],
  ["income_cents", "Buyer monthly income ($)", 7500],
  ["debt_cents", "Buyer monthly debt ($)", 900],
  ["score", "Credit score", 724],
  ["term", "Term (months)", 120],
] as const;
const BRANDS = ["Northwake (boats)", "Ridgeline (powersports)", "Larkspur (RVs)", "Coyote Works (power equipment)"];
const COPIES = 10;

export default function App() {
  const [board, setBoard] = useState<Board>();
  const [stage, setStage] = useState<Status | "">("");
  const [deal, setDeal] = useState<Deal>();
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({
    dealer: "Lakeside Marine", buyer: "Taylor Brooks", brand: "Northwake",
    ...Object.fromEntries(FIELDS.map(([name, , value]) => [name, String(value)])),
  });

  const refresh = useCallback(async () => {
    setBoard(await get<Board>(`/api/board${stage ? `?status=${stage}` : ""}`));
  }, [stage]);

  useEffect(() => {
    refresh().catch((e: Error) => setError(e.message));
  }, [refresh]);

  async function run(work: () => Promise<Deal | undefined>, message: string | (() => string) = "") {
    setBusy(true);
    setError("");
    setNote("");
    try {
      setDeal(await work());
      setNote(typeof message === "function" ? message() : message);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function payload() {
    const numbers = FIELDS.map(([name]) => [
      name, Math.round(Number(form[name]) * (name.endsWith("_cents") ? 100 : 1)),
    ]);
    return { dealer: form.dealer, buyer: form.buyer, brand: form.brand, ...Object.fromEntries(numbers) };
  }

  function submit(copies: number) {
    const key = newKey();
    let created = 0;
    run(async () => {
      const body = payload();
      const replies = await Promise.all(
        Array.from({ length: copies }, () => post<Deal>("/api/applications", body, key)),
      );
      created = tally(replies, "created");
      return replies[0];
    }, () => (copies > 1 ? `${copies} identical requests sent. Applications created: ${created}.` : ""));
  }

  function fund(id: number, copies: number) {
    let funded = 0;
    run(async () => {
      const replies = await Promise.all(
        Array.from({ length: copies }, () => post<Deal>(`/api/applications/${id}/fund`)),
      );
      funded = tally(replies, "funded_now");
      return replies[replies.length - 1];
    }, () => (copies > 1 ? `${copies} funding requests sent. Payments made: ${funded}.` : "Funded."));
  }

  const missing = deal?.stipulations.filter((s) => !s.received).length ?? 0;

  return (
    <main>
      <header>
        <div>
          <h1>Dealer funding desk</h1>
          <p>Prequalify a buyer for a boat, RV or powersports unit, collect the documents, fund the dealer once.</p>
        </div>
        <button disabled={busy} onClick={() => run(async () => { await post("/api/reset"); return undefined; }, "Sample data restored.")}>
          Reset sample data
        </button>
      </header>

      {error && <p className="error" role="alert">{error}</p>}
      {note && <p className="note" role="status">{note}</p>}

      <div className="columns">
        <section>
          <h2>New application</h2>
          <form onSubmit={(e) => { e.preventDefault(); submit(1); }}>
            {(["dealer", "buyer"] as const).map((name) => (
              <label key={name}>
                {name === "dealer" ? "Dealer" : "Buyer"}
                <input value={form[name]} onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
              </label>
            ))}
            <label>
              Brand
              <select value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })}>
                {BRANDS.map((label) => {
                  const value = label.slice(0, label.indexOf(" ("));
                  return <option key={value} value={value}>{label}</option>;
                })}
              </select>
            </label>
            {FIELDS.map(([name, label]) => (
              <label key={name}>
                {label}
                <input type="number" value={form[name]} onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
              </label>
            ))}
            <button className="primary" disabled={busy}>Get offers</button>
            <button type="button" disabled={busy} onClick={() => submit(COPIES)}>Send it {COPIES} times at once</button>
          </form>
        </section>

        <section>
          <h2>Deal</h2>
          {!deal && <p className="muted">Press Get offers, or open a deal in the queue.</p>}
          {deal && (
            <>
              <p>
                <strong>{deal.buyer}</strong> at {deal.dealer}. {deal.brand} {deal.unit_type.toLowerCase()},{" "}
                {money(deal.price_cents)} with {money(deal.down_cents)} down, score {deal.score}.
                <span className={`badge ${deal.status}`}>{STAGES[deal.status]}</span>
              </p>
              <p className="muted">Offers decided in {deal.decision_ms} ms.</p>
              {deal.offers.map((offer) => (
                <article key={offer.program_id} className={deal.chosen?.program_id === offer.program_id ? "offer chosen" : "offer"}>
                  <h3>{offer.program}{offer.captive && <span className="badge">Brand program</span>}</h3>
                  {offer.approved ? (
                    <p><strong>{money(offer.payment_cents)}/month</strong> at {offer.apr}% for {offer.term} months, {money(offer.amount_cents)} financed.</p>
                  ) : (
                    <p className="declined-text">
                      Not approved. {offer.reasons.join(" ")}
                      {offer.counter_down_cents !== null && ` It would approve with ${money(offer.counter_down_cents)} down.`}
                    </p>
                  )}
                  {offer.approved && deal.status === "prequalified" && (
                    <button disabled={busy} onClick={() => run(() => post<Deal>(`/api/applications/${deal.id}/offer`, { program_id: offer.program_id }))}>
                      Choose this offer
                    </button>
                  )}
                </article>
              ))}
              {deal.stipulations.length > 0 && (
                <>
                  <h3>Documents before funding</h3>
                  <ul>
                    {deal.stipulations.map((s) => (
                      <li key={s.id}>
                        <span>{s.name}</span>
                        {s.received ? <em>Received</em> : (
                          <button disabled={busy} onClick={() => run(() => post<Deal>(`/api/applications/${deal.id}/documents/${s.id}`))}>
                            Mark received
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                  <button className="primary" disabled={busy || missing > 0 || deal.status === "funded"} onClick={() => fund(deal.id, 1)}>
                    Fund deal
                  </button>
                  <button disabled={busy || missing > 0} onClick={() => fund(deal.id, COPIES)}>Fund {COPIES} times at once</button>
                  {missing > 0 && <p className="muted">{missing} document(s) still missing.</p>}
                </>
              )}
              <h3>History</h3>
              <ol>{deal.events.map((text, i) => <li key={i}>{text}</li>)}</ol>
            </>
          )}
        </section>
      </div>

      <section>
        <h2>Dealer queue</h2>
        <div className="tabs">
          <button aria-pressed={stage === ""} onClick={() => setStage("")}>All</button>
          {(Object.keys(STAGES) as Status[]).map((s) => (
            <button key={s} aria-pressed={stage === s} onClick={() => setStage(s)}>
              {STAGES[s]} ({board?.counts[s] ?? 0})
            </button>
          ))}
        </div>
        <p className="muted">Funded to dealers: {money(board?.funded_cents ?? 0)}</p>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>#</th><th>Buyer</th><th>Dealer</th><th>Unit</th><th>Price</th><th>Stage</th></tr>
            </thead>
            <tbody>
              {board?.applications.map((a) => (
                <tr key={a.id}>
                  <td>{a.id}</td>
                  <td><button className="link" onClick={() => run(() => get<Deal>(`/api/applications/${a.id}`))}>{a.buyer}</button></td>
                  <td>{a.dealer}</td>
                  <td>{a.brand} {a.unit_type.toLowerCase()}</td>
                  <td>{money(a.price_cents)}</td>
                  <td><span className={`badge ${a.status}`}>{STAGES[a.status]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <footer>Invented dealers, buyers, brands and lending rules. No credit is pulled.</footer>
    </main>
  );
}
