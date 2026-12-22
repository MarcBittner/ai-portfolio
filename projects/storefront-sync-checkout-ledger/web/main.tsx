import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

interface Variant { sku: string; brand: string; product: string; option_label: string; price_cents: number; stock: number; photo: string }
interface Line { id: number; product: string; option_label: string; qty: number; unit_cents: number; refunded_qty: number }
interface State {
  variants: Variant[];
  credit_cents: number;
  orders: { id: number; status: string; total_cents: number; credit_cents: number; card_cents: number; lines: Line[] }[];
  accounts: { id: string; label: string; balance_cents: number }[];
  ledger: { id: number; order_id: number | null; kind: string; label: string; amount_cents: number }[];
  updates: { id: number; product: string; option_label: string; status: string; note: string }[];
  check: { provider_cents: number; ledger_cents: number; all_accounts_cents: number; unfinished: number };
}
type Cart = Record<string, { qty: number; unit_cents: number; name: string }>;

const money = (c: number) => `${c < 0 ? "-" : ""}$${(Math.abs(c) / 100).toFixed(2)}`;
const newKey = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

function App() {
  const [state, setState] = useState<State>();
  const [cart, setCart] = useState<Cart>({});
  const [key, setKey] = useState(newKey);
  const [useCredit, setUseCredit] = useState(true);
  const [network, setNetwork] = useState("ok");
  const [shop, setShop] = useState("");
  const [ops, setOps] = useState({ sync: "", orders: "" });
  const [busy, setBusy] = useState(false);

  const load = async () => setState(await (await fetch("api/state")).json());
  useEffect(() => void load(), []);

  const post = async (path: string, data: object = {}) => {
    setBusy(true);
    try {
      const res = await fetch(path, { method: "POST", body: JSON.stringify(data) });
      const out = await res.json();
      await load();
      return (out.message ?? out.error) as string;
    } catch {
      return "The server did not answer. Try again.";
    } finally {
      setBusy(false);
    }
  };

  if (!state) return <header>Loading…</header>;

  const change = (next: Cart) => {
    setCart(next);
    setKey(newKey());
    setShop("");
  };
  const add = (v: Variant) =>
    change({ ...cart, [v.sku]: { qty: (cart[v.sku]?.qty ?? 0) + 1, unit_cents: cart[v.sku]?.unit_cents ?? v.price_cents, name: `${v.product}, ${v.option_label}` } });
  const lines = Object.entries(cart).map(([sku, l]) => ({ sku, ...l }));
  const total = lines.reduce((n, l) => n + l.qty * l.unit_cents, 0);
  const credit = useCredit ? Math.min(state.credit_cents, total) : 0;
  const { check } = state;
  const agrees = check.provider_cents === check.ledger_cents;

  return (
    <>
      <header>
        <h1>Catalog sync, checkout and a credit ledger that stays right to the cent</h1>
        <p>A marketplace sells what thousands of brands keep in their own stores. Prices and stock move, payment replies get lost, shoppers return things. Try each of those here. All brands, shoppers and money are invented.</p>
        <div className="row">
          <button disabled={busy} onClick={async () => { await post("api/reset"); change({}); setOps({ sync: "", orders: "" }); }}>Reset sample data</button>
        </div>
      </header>
      <main>
        <div>
          <section className="phone">
            <h2>Shopper app</h2>
            <p>Sam's store credit: <b data-testid="credit">{money(state.credit_cents)}</b></p>
            <div className="grid">
              {state.variants.map((v) => (
                <div className="item" key={v.sku}>
                  <img src={`photos/${v.photo}.svg`} alt={`${v.product}, ${v.option_label}`} />
                  <b>{v.product}</b>
                  <span>{v.option_label} · {money(v.price_cents)}</span>
                  <span className="muted">{v.brand} · {v.stock ? `${v.stock} left` : "sold out"}</span>
                  <button disabled={(cart[v.sku]?.qty ?? 0) >= v.stock} onClick={() => add(v)} aria-label={`Add ${v.product} ${v.option_label}`}>Add</button>
                </div>
              ))}
            </div>
            <h3>Cart</h3>
            {lines.length === 0 && <p className="muted">Empty. Press Add on an item.</p>}
            {lines.map((l) => <p key={l.sku}>{l.qty} × {l.name} at {money(l.unit_cents)}</p>)}
            <div className="row">
              <label><input type="checkbox" checked={useCredit} onChange={(e) => { setUseCredit(e.target.checked); setKey(newKey()); }} /> Use store credit</label>
            </div>
            <div className="row">
              <label>Payment network <select value={network} onChange={(e) => setNetwork(e.target.value)}>
                <option value="ok">Works</option>
                <option value="lost_reply">Charges, then the reply is lost</option>
                <option value="declined">Card declined</option>
              </select></label>
            </div>
            <p>Total {money(total)} = {money(credit)} credit + {money(total - credit)} card</p>
            <div className="row">
              <button className="main" disabled={busy || !lines.length} onClick={async () => setShop(await post("api/checkout", { key, useCredit, network, lines: lines.map(({ sku, qty, unit_cents }) => ({ sku, qty, unit_cents })) }))}>Pay</button>
              <button disabled={!lines.length} onClick={() => change({})}>Clear cart</button>
            </div>
            {shop && <div className="notice" role="status">{shop}</div>}
          </section>
        </div>
        <div>
          <section>
            <h2>Money check</h2>
            <div className="checks">
              <div className={agrees ? "" : "bad"}>Payment provider holds<b>{money(check.provider_cents)}</b></div>
              <div className={agrees ? "" : "bad"}>Our ledger says card money<b>{money(check.ledger_cents)}</b></div>
              <div>All accounts added up<b>{money(check.all_accounts_cents)}</b></div>
            </div>
            <p role="status" data-testid="verdict">{agrees ? "Provider and ledger agree to the cent." : `They differ by ${money(check.provider_cents - check.ledger_cents)}. Orders with no known result: ${check.unfinished}. Press Reconcile.`}</p>
          </section>
          <section>
            <h2>Orders, payments and refunds</h2>
            <div className="row">
              <button disabled={busy} onClick={async () => { setShop(""); setOps({ ...ops, orders: await post("api/reconcile") }); }}>Reconcile</button>
              <button disabled={busy} onClick={async () => setOps({ ...ops, orders: await post("api/race") })}>Two shoppers buy the last one</button>
            </div>
            {ops.orders && <div className="notice" role="status">{ops.orders}</div>}
            <div className="scroll"><table>
              <thead><tr><th>Order</th><th>Status</th><th>Items</th><th className="num">Credit</th><th className="num">Card</th></tr></thead>
              <tbody>
                {state.orders.length === 0 && <tr><td colSpan={5} className="muted">No orders yet. Pay for something in the shopper app.</td></tr>}
                {state.orders.map((o) => (
                  <tr key={o.id}>
                    <td>{o.id}</td>
                    <td><span className={`tag ${o.status}`}>{o.status}</span></td>
                    <td>{o.lines.map((l) => (
                      <div key={l.id} className="row">
                        <span>{l.qty} × {l.product}, {l.option_label}{l.refunded_qty > 0 && ` (${l.refunded_qty} refunded)`}</span>
                        {o.status === "paid" && l.refunded_qty < l.qty && (
                          <button disabled={busy} onClick={async () => { setShop(""); setOps({ ...ops, orders: await post("api/refund", { key: newKey(), orderId: o.id, lineId: l.id }) }); }}>Refund 1</button>
                        )}
                      </div>
                    ))}</td>
                    <td className="num">{money(o.credit_cents)}</td>
                    <td className="num">{money(o.card_cents)}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          </section>
          <section>
            <h2>Brand stores and catalog sync</h2>
            <div className="row">
              <button disabled={busy} onClick={async () => setOps({ ...ops, sync: await post("api/brands/edit") })}>Brands change their stores</button>
              <button className="main" disabled={busy} onClick={async () => setOps({ ...ops, sync: await post("api/sync") })}>Sync catalog</button>
            </div>
            {ops.sync && <div className="notice" role="status">{ops.sync}</div>}
            {state.updates.length > 0 && (
              <div className="scroll"><table>
                <thead><tr><th>From the brand</th><th>Result</th><th>What happened</th></tr></thead>
                <tbody>{state.updates.map((u) => (
                  <tr key={u.id}><td>{u.product}, {u.option_label}</td><td><span className={`tag ${u.status}`}>{u.status === "new" ? "waiting" : u.status}</span></td><td>{u.note}</td></tr>
                ))}</tbody>
              </table></div>
            )}
          </section>
          <section>
            <h2>Credit ledger</h2>
            <p className="muted">Every movement is two or more lines that add to zero. Lines are never edited.</p>
            <div className="scroll"><table>
              <thead><tr><th>Order</th><th>Why</th><th>Account</th><th className="num">Amount</th></tr></thead>
              <tbody>{state.ledger.slice(0, 14).map((p) => (
                <tr key={p.id}><td>{p.order_id ?? "-"}</td><td>{p.kind.replace(/^refund .*/, "refund")}</td><td>{p.label}</td><td className="num">{money(p.amount_cents)}</td></tr>
              ))}</tbody>
            </table></div>
          </section>
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
