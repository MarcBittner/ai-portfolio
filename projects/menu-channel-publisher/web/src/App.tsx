import { useEffect, useState } from "react";

type Item = { id: number; pos_id: string; category: string; name: string; price_cents: number; available: boolean };
type Shown = { name: string; price_cents: number; available: boolean } | null;
type Channel = { id: number; name: string; markup_pct: number; name_limit: number; out_of_date: number;
  menu: { item_id: number; shown: Shown; stale: boolean }[] };
type Job = { id: number; channel_id: number; status: string; attempts: number; error: string | null;
  item_id: number | null; events: string[] };
type Order = { id: number; channel: string; external_id: string; status: string; error_code: string | null;
  error: string | null; note: string | null; summary: string; total_cents: number };
type State = { items: Item[]; channels: Channel[]; jobs: Job[]; orders: Order[];
  stats: { published: number; failed: number; retries: number } };
type Note = { text: string; source: string; checked: string };

const money = (c: number) => `$${(c / 100).toFixed(2)}`;
const STATUS: Record<string, string> = { queued: "Queued", retrying: "Retrying",
  done: "Published", unchanged: "No change", failed: "Failed" };

async function call(path: string, body?: unknown) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
  const data = await r.json();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That input was not accepted");
  return data;
}

export function App() {
  const [s, setS] = useState<State | null>(null);
  const [error, setError] = useState("");
  const [notes, setNotes] = useState<Record<number, Note | "loading">>({});
  const [short, setShort] = useState<Record<number, string>>({});
  const [testChannel, setTestChannel] = useState(1);
  const [testItem, setTestItem] = useState(1);

  const load = () => fetch("/api/state").then((r) => r.json()).then(setS).catch(() => setError("Cannot reach the API"));
  useEffect(() => {
    load();
    const t = setInterval(load, 1000);
    return () => clearInterval(t);
  }, []);

  const act = async (path: string, body?: unknown) => {
    setError("");
    try {
      await call(path, body);
    } catch (e) {
      setError((e as Error).message);
    }
    await load();
  };

  const explain = async (id: number) => {
    setNotes((n) => ({ ...n, [id]: "loading" }));
    try {
      const note = await call(`/api/orders/${id}/explain`);
      setNotes((n) => ({ ...n, [id]: note }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!s) return <main><p>{error || "Loading the menu..."}</p></main>;
  const stale = s.channels.filter((c) => c.out_of_date > 0).length;
  const rejected = s.orders.filter((o) => o.status === "rejected").length;
  const itemName = (id: number | null) => s.items.find((i) => i.id === id)?.name ?? "";

  return (
    <main>
      <header>
        <div>
          <h1>Menu channel publisher</h1>
          <p>One restaurant menu, published to every ordering channel, with orders going back into the POS.</p>
        </div>
        <button className="quiet" onClick={() => { setNotes({}); setShort({}); act("/api/reset"); }}>Reset sample data</button>
      </header>

      <section className="tiles">
        <div className={stale ? "tile bad" : "tile"}><b>{stale} of {s.channels.length}</b>channels show an out-of-date menu</div>
        <div className={rejected ? "tile bad" : "tile"}><b>{rejected}</b>orders rejected by the POS</div>
        <div className="tile"><b>{s.stats.retries}</b>publish retries</div>
        <div className={s.stats.failed ? "tile bad" : "tile"}><b>{s.stats.failed}</b>failed publish jobs</div>
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <section>
        <h2>Orders into the POS</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Order</th><th>Channel</th><th>Items</th><th>Paid</th><th>Result</th></tr></thead>
            <tbody>
              {s.orders.map((o) => (
                <tr key={o.id} className={o.status === "rejected" ? "stale" : ""}>
                  <td>{o.external_id}</td><td>{o.channel}</td><td>{o.summary}</td><td>{money(o.total_cents)}</td>
                  <td className="result">
                    {o.status === "in_pos" && <span className="pill ok">In POS</span>}
                    {o.status === "cancelled" && <span className="pill">Cancelled</span>}
                    {o.status === "rejected" && <span className="pill bad">Rejected: {o.error_code}</span>}
                    {o.status === "rejected" && <div>{o.error}</div>}
                    {o.note && <div>{o.note}</div>}
                    {o.status === "rejected" && (
                      <div className="actions">
                        <button onClick={() => explain(o.id)}>Explain with AI</button>
                        <button onClick={() => act(`/api/orders/${o.id}/settle`)}>
                          {o.error_code === "PRICE_MISMATCH" ? "Send to kitchen at price paid" : "Cancel and refund"}
                        </button>
                      </div>
                    )}
                    {notes[o.id] === "loading" && <div className="note">Writing the note...</div>}
                    {notes[o.id] && notes[o.id] !== "loading" && (() => {
                      const n = notes[o.id] as Note;
                      return <div className="note">{n.text}<small>{n.source}. {n.checked}.</small></div>;
                    })()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="actions">
          <label>Channel <select value={testChannel} onChange={(e) => setTestChannel(Number(e.target.value))}>
            {s.channels.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <label>Item <select value={testItem} onChange={(e) => setTestItem(Number(e.target.value))}>
            {s.items.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></label>
          <button onClick={() => act(`/api/channels/${testChannel}/test-order/${testItem}`)}>Place test order</button>
        </div>
      </section>

      <section>
        <div className="head">
          <h2>Menu on each channel</h2>
          <button className="primary" onClick={() => act("/api/publish")}>Publish to all channels</button>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>Master menu (POS)</th>
              {s.channels.map((c) => <th key={c.id}>{c.name}{c.markup_pct ? ` (+${c.markup_pct}%)` : ""}</th>)}</tr></thead>
            <tbody>
              {s.items.map((i, row) => (
                <tr key={i.id}>
                  <td><strong>{i.name}</strong><div>{i.pos_id} · {money(i.price_cents)}{i.available ? "" : " · sold out"}</div>
                    <button onClick={() => act(`/api/items/${i.id}/availability`, { available: !i.available })}>
                      {i.available ? "Mark sold out" : "Back in stock"}</button></td>
                  {s.channels.map((c) => {
                    const m = c.menu[row];
                    return (
                      <td key={c.id} className={m.stale ? "stale" : ""}>
                        {m.shown ? <>{money(m.shown.price_cents)}{!m.shown.available && " · sold out"}
                          {m.shown.name !== i.name && <div>as "{m.shown.name}"</div>}</> : "Not listed"}
                        {m.stale && <div className="flag">out of date</div>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Publish jobs</h2>
        <div className="jobs">
          {s.jobs.length === 0 && <p>No publish has run yet. Press Publish to all channels.</p>}
          {s.jobs.map((j) => {
            const ch = s.channels.find((c) => c.id === j.channel_id)!;
            return (
              <article key={j.id}>
                <h3>{ch.name} <span className={`pill ${j.status === "done" ? "ok" : j.status === "failed" ? "bad" : ""}`}>{STATUS[j.status]}</span></h3>
                <ol>{j.events.map((e, n) => <li key={n}>{e}</li>)}</ol>
                {j.status === "failed" && j.item_id && (
                  <form className="actions" onSubmit={(e) => { e.preventDefault();
                    act("/api/short-names", { channel_id: ch.id, item_id: j.item_id, name: short[ch.id] ?? "" }); }}>
                    <label>Short name for {itemName(j.item_id)}
                      <input value={short[ch.id] ?? ""} maxLength={ch.name_limit} placeholder={`${ch.name_limit} characters or fewer`}
                        onChange={(e) => setShort({ ...short, [ch.id]: e.target.value })} required /></label>
                    <button type="submit">Save and republish</button>
                  </form>
                )}
              </article>
            );
          })}
        </div>
      </section>
      <footer>Invented restaurant and data. The channels are simulated inside this app.</footer>
    </main>
  );
}
