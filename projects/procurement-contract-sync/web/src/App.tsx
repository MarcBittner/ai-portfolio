import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import type { Customer, Meta, Order, Result, State } from "./types";
import { money, OUTCOME, STATUS, used } from "./view";

export function App() {
  const [meta, setMeta] = useState<Meta>();
  const [who, setWho] = useState(0);
  const [state, setState] = useState<State>();
  const [sample, setSample] = useState("clean");
  const [text, setText] = useState("");
  const [mode, setMode] = useState("ok");
  const [outcome, setOutcome] = useState("");
  const [selected, setSelected] = useState<number>();
  const [error, setError] = useState("");
  const [isolation, setIsolation] = useState("");
  const [busy, setBusy] = useState(false);

  const customer: Customer | undefined = meta?.customers[who];
  const key = customer?.api_key;
  const message = customer?.samples.find((s) => s.id === sample);

  const load = useCallback(async () => { if (key) setState(await call<State>("/api/state", key)); }, [key]);
  useEffect(() => { call<Meta>("/api/meta").then(setMeta).catch((e) => setError(e.message)); }, []);
  useEffect(() => { load().catch((e) => setError(e.message)); }, [load]);
  useEffect(() => { if (message) setText(JSON.stringify(message.payload, null, 2)); }, [message]);

  async function run(work: () => Promise<Result | void>) {
    setBusy(true); setError(""); setOutcome(""); setIsolation("");
    try {
      const result = await work();
      if (result) { setOutcome(OUTCOME[result.outcome]); setSelected(result.order_id); }
    } catch (e) { setError((e as Error).message); }
    await load().catch(() => undefined);
    setBusy(false);
  }

  if (!meta || !customer || !state) return <main>{error ? <p role="alert">{error}</p> : "Loading..."}</main>;
  const order: Order | undefined = state.orders.find((o) => o.id === selected);
  const other = meta.customers[1 - who];

  const isolate = () => run(async () => {
    const theirs = await call<State>("/api/state", other.api_key);
    const id = theirs.orders[0].id;
    try {
      await call(`/api/orders/${id}`, customer.api_key);
      setIsolation("The order was returned. Isolation failed.");
    } catch (e) {
      setIsolation(`Asked for ${other.name}'s order ${theirs.orders[0].external_id} with ${customer.name}'s key. Answer ${(e as Error).message}`);
    }
  });

  return (
    <main>
      <header>
        <div>
          <h1>Procurement to contract sync</h1>
          <p>Purchase orders from procurement and ERP systems, checked against the signed contract before they post.</p>
        </div>
        <div className="row">
          <label>Customer{" "}
            <select value={who} onChange={(e) => { setWho(Number(e.target.value)); setSelected(undefined); setOutcome(""); setError(""); setIsolation(""); }}>
              {meta.customers.map((c, i) => <option key={c.id} value={i}>{c.name}</option>)}
            </select>
          </label>
          <button className="quiet" disabled={busy} onClick={() => run(async () => { await call("/api/reset", key, {}, "POST"); setSelected(undefined); })}>Reset sample data</button>
        </div>
      </header>

      <section className="panel">
        <h2>1. Incoming purchase order</h2>
        <div className="row">
          <label>Message{" "}
            <select value={sample} onChange={(e) => setSample(e.target.value)}>
              {customer.samples.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          </label>
          <label>ERP behaviour{" "}
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              {Object.entries(meta.erp_modes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <button disabled={busy} onClick={() => run(() => call<Result>("/api/deliveries", key, { source: message!.source, payload: JSON.parse(text), erp_mode: mode }))}>Send order</button>
        </div>
        <details>
          <summary>Message as it arrives from the {meta.sources[message!.source]} (editable)</summary>
          <textarea aria-label="Message JSON" rows={14} value={text} onChange={(e) => setText(e.target.value)} />
          {Object.keys(customer.overrides).length > 0 && <p>This customer's own field names, set as configuration: <code>{JSON.stringify(customer.overrides)}</code></p>}
        </details>
        {outcome && <p className="outcome" role="status">{outcome}</p>}
        {error && <p role="alert">{error}</p>}
      </section>

      <section className="panel">
        <h2>2. Orders ({state.erp_documents} ERP documents)</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Order</th><th>Supplier</th><th>Total</th><th>Status</th><th>ERP document</th></tr></thead>
            <tbody>
              {state.orders.map((o) => (
                <tr key={o.id} className={o.id === selected ? "selected" : ""}>
                  <td><button className="quiet" onClick={() => setSelected(o.id)}>{o.external_id}</button></td>
                  <td>{o.supplier_name}</td><td>{money(o.total)}</td>
                  <td><span className={`badge ${o.status}`}>{STATUS[o.status]}</span></td>
                  <td>{o.erp_document ?? "none"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {order && (
          <div className="detail">
            <h3>{order.external_id}, revision {order.version}, net {order.terms_days}</h3>
            <div className="scroll">
              <table>
                <thead><tr><th>Line</th><th>Description</th><th>Amount</th><th>Contract</th></tr></thead>
                <tbody>{order.lines.map((l) => <tr key={l.line_no}><td>{l.line_no}</td><td>{l.description}</td><td>{money(l.amount)}</td><td>{l.contract_ref}</td></tr>)}</tbody>
              </table>
            </div>
            {order.status === "held" && order.issues.map((i, n) => <p key={n} className="issue"><strong>{i.message}</strong> {order.next_steps[n]}</p>)}
            {order.status === "waiting_retry" && <p className="issue">{order.next_steps[0]}</p>}
            <div className="row">
              {order.status === "held" && order.can_approve && <button disabled={busy} onClick={() => run(() => call<Result>(`/api/orders/${order.id}/resolve`, key, { action: "approve" }))}>{order.approve_label}</button>}
              {order.status === "held" && <button className="quiet" disabled={busy} onClick={() => run(() => call<Result>(`/api/orders/${order.id}/resolve`, key, { action: "reject" }))}>Reject order</button>}
              {order.status === "waiting_retry" && <button disabled={busy} onClick={() => run(() => call<Result>(`/api/orders/${order.id}/retry`, key, {}, "POST"))}>Retry ERP post</button>}
            </div>
            <ol className="trail">{order.events.map((e, n) => <li key={n}><code>{e.step}</code> {e.detail}</li>)}</ol>
          </div>
        )}
      </section>

      <section className="panel">
        <h2>3. Contracts and what has been spent against them</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Contract</th><th>Supplier</th><th>Committed of limit</th><th>Terms</th><th>Orders</th></tr></thead>
            <tbody>
              {state.contracts.map((k) => (
                <tr key={k.ref}>
                  <td>{k.ref}<br /><small>{k.title}, ends {k.ends}</small></td>
                  <td>{k.supplier}</td>
                  <td><meter min={0} max={100} value={used(k.committed, k.limit)} /><br />{money(k.committed)} of {money(k.limit)}</td>
                  <td>net {k.terms_days}</td>
                  <td>{k.orders.join(", ") || "none"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h2>Suppliers, one record with each system's own number</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Supplier</th><th>Tax ID</th><th>Known as</th></tr></thead>
            <tbody>{state.suppliers.map((s) => <tr key={s.tax_id}><td>{s.name}</td><td>{s.tax_id}</td><td>{s.ids.join(", ")}</td></tr>)}</tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>4. Customer separation</h2>
        <button className="quiet" disabled={busy} onClick={isolate}>Try to open {other.name}'s order</button>
        {isolation && <p className="outcome" role="status">{isolation}</p>}
      </section>
      <footer>All companies, contracts and orders are invented. Everyone shares this data; Reset puts it back.</footer>
    </main>
  );
}
