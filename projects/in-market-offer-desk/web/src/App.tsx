import { useCallback, useEffect, useState } from "react";
import { CATEGORIES, CHANNELS, CHANNEL_LABEL, type CampaignInput, type Category, type Channel, type Forecast, type Report } from "../../src/types";

interface Overview {
  categories: { category: Category; browsing: number; warm: number; hot: number }[];
  orders: { id: string; name: string; total: number; campaignId: number | null }[];
  campaigns: { id: number; category: string; discountPct: number; offered: number; held: number; simulated: boolean }[];
}
interface Sample { channel: Channel; shopper: string; score: number; message: string }
interface Detail { simulated: boolean; report: Report; messages: Sample[] }

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? `Request failed (${res.status})`);
  return data as T;
}

const usd = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const DEFAULTS: CampaignInput = { category: "Bedding", minScore: 15, discountPct: 15, budgetUsd: 1500, holdoutPct: 25, channels: ["email", "app", "assistant", "publisher"] };

export function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [input, setInput] = useState<CampaignInput>(DEFAULTS);
  const [preview, setPreview] = useState<{ forecast: Forecast; samples: Sample[] } | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState("");
  const [shopify, setShopify] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);

  const refresh = () => setVersion((v) => v + 1);
  const run = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    api<Overview>("/api/overview").then(setOverview).catch((e: Error) => setError(e.message));
  }, [version]);

  useEffect(() => {
    let stale = false;
    const timer = setTimeout(() => {
      api<{ forecast: Forecast; samples: Sample[] }>("/api/preview", input)
        .then((p) => !stale && (setPreview(p), setError("")))
        .catch((e: Error) => !stale && (setPreview(null), setError(e.message)));
    }, 250);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [input, version]);

  useEffect(() => {
    let stale = false;
    if (selected === null) setDetail(null);
    else api<Detail>(`/api/campaigns/${selected}`).then((d) => !stale && setDetail(d)).catch((e: Error) => !stale && setError(e.message));
    return () => {
      stale = true;
    };
  }, [selected, version]);

  const set = <K extends keyof CampaignInput>(key: K, value: CampaignInput[K]) => setInput((i) => ({ ...i, [key]: value }));
  const f = preview?.forecast;

  return (
    <main>
      <header>
        <div>
          <h1>Reach shoppers while they are in market</h1>
          <p>Juniper Loom, an invented home goods brand. Pick who gets an offer, hold some back, and see what the offer actually added.</p>
        </div>
        <button
          className="ghost"
          disabled={busy}
          onClick={() => run(async () => {
            await api("/api/reset", {});
            setInput(DEFAULTS);
            setSelected(null);
            setShopify("");
            refresh();
          })}
        >
          Reset sample data
        </button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section>
        <h2>Live intent by category</h2>
        <div className="cards">
          {overview?.categories.map((c) => (
            <button key={c.category} className={`card ${input.category === c.category ? "on" : ""}`} onClick={() => set("category", c.category)}>
              <strong>{c.category}</strong>
              <span className="big">{c.hot}</span>
              <span>ready to buy (score 50+)</span>
              <span className="muted">{c.warm} warming up · {c.browsing} browsed</span>
            </button>
          ))}
        </div>
      </section>

      <div className="split">
        <section>
          <h2>Build an offer campaign</h2>
          <label>Product category
            <select value={input.category} onChange={(e) => set("category", e.target.value as Category)}>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
          <div className="pair">
            <label>Minimum intent score
              <input type="number" min={0} max={100} value={input.minScore} onChange={(e) => set("minScore", e.target.valueAsNumber)} />
            </label>
            <label>Discount %
              <input type="number" min={5} max={40} value={input.discountPct} onChange={(e) => set("discountPct", e.target.valueAsNumber)} />
            </label>
            <label>Discount budget $
              <input type="number" min={50} step={50} value={input.budgetUsd} onChange={(e) => set("budgetUsd", e.target.valueAsNumber)} />
            </label>
            <label>Holdout %
              <input type="number" min={0} max={50} value={input.holdoutPct} onChange={(e) => set("holdoutPct", e.target.valueAsNumber)} />
            </label>
          </div>
          <fieldset>
            <legend>Channels, in order of preference</legend>
            {CHANNELS.map((ch) => (
              <label key={ch} className="check">
                <input
                  type="checkbox"
                  checked={input.channels.includes(ch)}
                  onChange={(e) => set("channels", CHANNELS.filter((x) => (x === ch ? e.target.checked : input.channels.includes(x))))}
                />
                {CHANNEL_LABEL[ch]}
              </label>
            ))}
          </fieldset>
          <button
            disabled={busy || !f || f.offered === 0}
            onClick={() => run(async () => {
              const { id } = await api<{ id: number }>("/api/campaigns", input);
              setSelected(id);
              refresh();
            })}
          >
            Launch campaign
          </button>
          <p className="muted">Nothing is sent. Launching records who would get which message.</p>
        </section>

        <section>
          <h2>Who this reaches</h2>
          {f ? (
            <>
              <div className="stats">
                <div><span className="big">{f.offered}</span>get the offer</div>
                <div><span className="big">{f.held}</span>held back</div>
                <div><span className="big">{f.expectedOrders}</span>orders expected</div>
                <div><span className="big">{usd(f.expectedDiscountUsd)}</span>discount expected</div>
              </div>
              <p className="muted">
                Of {f.inCategory} shoppers who browsed {input.category.toLowerCase()}, left out: {f.excluded.belowScore} below the score,{" "}
                {f.excluded.boughtRecently} bought in the last 30 days, {f.excluded.noChannel} not opted in to these channels, {f.excluded.overBudget} past the budget.
              </p>
              {preview.samples.map((s) => <Message key={s.channel} s={s} />)}
            </>
          ) : (
            <p className="muted">Fix the settings to see the audience.</p>
          )}
        </section>
      </div>

      <section>
        <h2>Campaign results</h2>
        {!overview?.campaigns.length && <p className="muted">No campaign yet. Launch one above.</p>}
        <div className="tabs">
          {overview?.campaigns.map((c) => (
            <button key={c.id} className={selected === c.id ? "on" : "ghost"} onClick={() => setSelected(c.id)}>
              OFFER-{c.id} · {c.category} {c.discountPct}% · {c.offered} shoppers
            </button>
          ))}
        </div>
        {detail && selected !== null && (
          <>
            {!detail.simulated && (
              <p>
                <button
                  disabled={busy}
                  onClick={() => run(async () => {
                    await api(`/api/campaigns/${selected}/simulate`, {});
                    refresh();
                  })}
                >
                  Simulate one week of orders
                </button>
              </p>
            )}
            {detail.simulated && (
              <>
                <p className="verdict">{detail.report.verdict}</p>
                <div className="scroll">
                  <table>
                    <thead><tr><th>Group</th><th>Shoppers</th><th>Orders</th><th>Bought</th><th>Sales</th></tr></thead>
                    <tbody>
                      {(["offer", "holdout"] as const).map((k) => {
                        const a = detail.report[k];
                        return (
                          <tr key={k}>
                            <td>{k === "offer" ? "Got the offer" : "Held back"}</td>
                            <td>{a.shoppers}</td>
                            <td>{a.orders}</td>
                            <td>{a.shoppers ? `${((100 * a.orders) / a.shoppers).toFixed(1)}%` : "n/a"}</td>
                            <td>{usd(a.revenueUsd)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="stats">
                  <div><span className="big">{detail.report.extraOrders}</span>extra orders</div>
                  <div><span className="big">{usd(detail.report.extraRevenueUsd)}</span>extra sales</div>
                  <div><span className="big">{usd(detail.report.discountUsd)}</span>discount given</div>
                  <div><span className="big">{detail.report.costPerExtraOrderUsd === null ? "n/a" : usd(detail.report.costPerExtraOrderUsd)}</span>per extra order</div>
                </div>
                <p className="muted">{detail.report.byChannel.map((c) => `${CHANNEL_LABEL[c.channel]}: ${c.orders} of ${c.shoppers} bought`).join(" · ")}</p>
              </>
            )}
            <h3>Messages for the strongest intent</h3>
            {detail.messages.map((s) => <Message key={s.shopper + s.score + s.channel} s={s} />)}
          </>
        )}
      </section>

      <section>
        <h2>Shopify order feed</h2>
        <p>Orders arrive as signed webhooks. Shopify can deliver the same one twice; it is counted once.</p>
        <div className="tabs">
          {([["Send a test order", false], ["Send the same order again", true]] as const).map(([label, again]) => (
            <button
              key={label}
              className="ghost"
              disabled={busy}
              onClick={() => run(async () => {
                const { stored } = await api<{ stored: boolean }>("/api/demo/shopify-order", { again });
                setShopify(stored ? "Order stored." : "Duplicate delivery ignored. Nothing was counted twice.");
                refresh();
              })}
            >
              {label}
            </button>
          ))}
        </div>
        {shopify && <p className="verdict" role="status">{shopify}</p>}
        <div className="scroll">
          <table>
            <thead><tr><th>Latest orders</th><th>Shopper</th><th>Total</th><th>Campaign code</th></tr></thead>
            <tbody>
              {overview?.orders.map((o) => (
                <tr key={o.id}>
                  <td>#{o.id}</td><td>{o.name}</td><td>{usd(o.total)}</td><td>{o.campaignId ? `OFFER-${o.campaignId}` : "none"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function Message({ s }: { s: Sample }) {
  return (
    <blockquote>
      <small>{CHANNEL_LABEL[s.channel]} · {s.shopper} · intent {s.score}</small>
      {s.message}
    </blockquote>
  );
}
