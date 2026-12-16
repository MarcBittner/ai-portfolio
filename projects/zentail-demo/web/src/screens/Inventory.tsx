import { useCallback, useEffect, useState } from "react";
import { About, BurstResult, DriftRow, InventoryView, WebhookResult, get, post } from "../api";
import { money } from "../format";

const CHANNELS = [
  { id: "meridian", name: "Meridian Market" },
  { id: "birchline", name: "Birchline" },
  { id: "tallowpost", name: "Tallowpost" },
  { id: "quillhaus", name: "Quillhaus" },
];

export function Inventory({ tick, onChange, about }: { tick: number; onChange: () => void; about: About | null }) {
  const [inv, setInv] = useState<InventoryView | null>(null);
  const [drift, setDrift] = useState<DriftRow[]>([]);
  const [burst, setBurst] = useState<BurstResult | null>(null);
  const [hooks, setHooks] = useState<WebhookResult[]>([]);
  const [channel, setChannel] = useState("meridian");
  const [sku, setSku] = useState("LMP-102");
  const [repairNote, setRepairNote] = useState<string | null>(null);

  const load = useCallback(async () => {
    setInv(await get<InventoryView>("/api/inventory"));
    setDrift((await get<{ drifted: DriftRow[] }>("/api/drift")).drifted);
  }, []);

  useEffect(() => {
    void load();
  }, [load, tick]);

  const runBurst = async () => {
    setBurst(await post<BurstResult>("/api/orders/burst"));
    onChange();
    void load();
  };

  const send = async (mode: "new" | "duplicate" | "bad_signature") => {
    const r = await post<WebhookResult>("/api/webhooks/send", { channel, sku, qty: 1, mode });
    setHooks((h) => [r, ...h].slice(0, 6));
    onChange();
    void load();
  };

  const simulate = async () => {
    await post("/api/drift/simulate", { channel: "meridian", sku: "KIT-201", delta_qty: -4 });
    setRepairNote(null);
    void load();
  };

  const repair = async () => {
    const r = await post<{ repaired: number }>("/api/drift/repair?wait=1");
    setRepairNote(
      r.repaired === 0
        ? "Nothing to repair: every live listing already matched the platform."
        : `Repaired ${r.repaired} drifted ${r.repaired === 1 ? "listing" : "listings"}: re-published from the platform record.`,
    );
    onChange();
    void load();
  };

  return (
    <div data-t="inventory">
      <div className="two">
        <section className="panel" data-t="burst">
          <h3>Oversell guard</h3>
          <p>
            Two channels send 16 orders at once for Brass Desk Lamp (LMP-101), 21 units in total,
            against 10 in stock. The stock update is one guarded statement, so it cannot go below zero.
          </p>
          <button id="b-burst" className="primary" onClick={() => void runBurst()}>
            Run order burst
          </button>
          {burst && (
            <div className="result" data-t="burst-result">
              <p>
                <strong>{burst.units_requested}</strong> units requested, <strong>{burst.units_accepted}</strong>{" "}
                accepted, <strong>{burst.orders_rejected}</strong> orders rejected. Stock left:{" "}
                <strong>{burst.remaining}</strong> (never below 0).
              </p>
              <ul className="small">
                {burst.results.map((r) => (
                  <li key={r.order_id} className={r.status === "accepted" ? "ok" : "bad"}>
                    {r.order_id} · {r.channel} · {r.qty} unit{r.qty > 1 ? "s" : ""} · {r.status}
                    {r.reason ? ` (${r.reason})` : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <section className="panel" data-t="webhook">
          <h3>Signed order webhook</h3>
          <p>
            A channel posts an order with an HMAC signature. Each event id is processed once. Signing
            secret (synthetic): <code>{about?.webhook_secret ?? "demo-webhook-secret-synthetic"}</code>
          </p>
          <div className="row">
            <select value={channel} onChange={(e) => setChannel(e.target.value)} aria-label="Channel">
              {CHANNELS.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <select value={sku} onChange={(e) => setSku(e.target.value)} aria-label="Product">
              {(inv?.products ?? []).map((p) => (
                <option key={p.sku} value={p.sku}>
                  {p.sku} ({p.qty} in stock)
                </option>
              ))}
            </select>
          </div>
          <div className="row">
            <button id="w-new" className="primary" onClick={() => void send("new")}>
              Send signed order
            </button>
            <button id="w-dup" onClick={() => void send("duplicate")}>
              Send the same event again
            </button>
            <button id="w-bad" onClick={() => void send("bad_signature")}>
              Send with bad signature
            </button>
          </div>
          <ul className="small" data-t="webhook-log">
            {hooks.map((h, i) => (
              <li key={`${h.body.event_id}-${i}`} className={h.http_status === 200 ? "ok" : "bad"}>
                {h.body.event_id} · {h.body.order_id} · HTTP {h.http_status} · {h.status}
                {h.processed === false ? " (already processed, no change)" : ""}
                {h.reason ? ` (${h.reason})` : ""}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="panel" data-t="drift">
        <h3>Drift between platform and channels</h3>
        <p>
          The platform compares each live listing with its own record. A channel that shows more stock
          than the platform has is an oversell risk.
        </p>
        <div className="row">
          <button id="d-sim" onClick={() => void simulate()}>
            Simulate a channel-side sale
          </button>
          <button id="d-repair" className="primary" onClick={() => void repair()}>
            Repair drift
          </button>
        </div>
        {repairNote && <p className="ok" data-t="repair-note">{repairNote}</p>}
        {drift.length === 0 ? (
          <p className="ok">No drift: every live listing matches the platform.</p>
        ) : (
          <table className="grid small">
            <thead>
              <tr>
                <th>SKU</th>
                <th>Channel</th>
                <th>Platform qty</th>
                <th>Channel qty</th>
                <th>Platform price</th>
                <th>Channel price</th>
                <th>Risk</th>
              </tr>
            </thead>
            <tbody>
              {drift.map((d) => (
                <tr key={`${d.sku}-${d.channel}`}>
                  <td>{d.sku}</td>
                  <td>{d.channel}</td>
                  <td>{d.platform_qty}</td>
                  <td>{d.channel_qty}</td>
                  <td>{money(d.platform_price_cents)}</td>
                  <td>{money(d.channel_price_cents)}</td>
                  <td className={d.oversell_risk ? "bad" : ""}>{d.oversell_risk ? "oversell risk" : d.kinds.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <div className="two">
        <section className="panel">
          <h3>Orders</h3>
          <table className="grid small">
            <thead>
              <tr>
                <th>Order</th>
                <th>Channel</th>
                <th>SKU</th>
                <th>Qty</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {(inv?.orders ?? []).slice(0, 10).map((o) => (
                <tr key={`${o.channel}-${o.order_id}`}>
                  <td>{o.order_id}</td>
                  <td>{o.channel}</td>
                  <td>{o.sku}</td>
                  <td>{o.qty}</td>
                  <td className={o.status === "accepted" ? "ok" : "bad"}>{o.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(inv?.orders.length ?? 0) === 0 && <p className="muted">No orders yet in this session.</p>}
        </section>
        <section className="panel">
          <h3>Audit trail</h3>
          <ul className="small">
            {(inv?.audit ?? []).map((a, i) => (
              <li key={i}>
                <strong>{a.kind}</strong> {a.detail}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
