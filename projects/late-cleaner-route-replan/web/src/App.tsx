import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, send, type Night, type Option } from "./api";
import { customerMessage, headline, NightStore } from "./store";
import { Timeline } from "./Timeline";
import { VanPhone } from "./VanPhone";

const toProblem = (el: HTMLDivElement | null) => el?.scrollIntoView({ block: "center" });

type Problem = { text: string; changed: string[] };

export function App() {
  const store = useRef<NightStore>(null);
  store.current ??= new NightStore(send, localStorage);
  const [night, setNight] = useState<Night | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [shown, setShown] = useState("");
  const [person, setPerson] = useState("205");
  const [own, setOwn] = useState<string | null>(null);
  const [hub, setHub] = useState("40.0000, -100.0000");
  const [round, setRound] = useState(0); // a new round clears what the phones remember
  const sample = useRef("");
  const lock = useRef(false);

  const run = useCallback(async (job: () => Promise<Night>): Promise<Night | null> => {
    if (lock.current) return null;
    lock.current = true; setBusy(true); setProblem(null);
    try {
      const n = await job();
      if (n.sample) sample.current = n.sample;
      setNight(n);
      return n;
    } catch (e) {
      setProblem({ text: e instanceof ApiError ? e.message : "Something went wrong. Try again.", changed: e instanceof ApiError ? e.changed : [] });
      return null;
    } finally { lock.current = false; setBusy(false); }
  }, []);
  const act = (what: string, body?: Record<string, unknown>) => run(() => store.current!.act(what, body));
  const reset = async () => { if (await run(() => store.current!.fresh())) { setShown(""); setOwn(null); setPerson("205"); setRound(round + 1); } };

  useEffect(() => { void run(() => store.current!.open()); }, [run]);

  const alert = problem && (
    <div className="error" role="alert" ref={toProblem}><b>{problem.text}</b>
      {problem.changed.length > 0 && <ul>{problem.changed.map((c) => <li key={c}>{c}</li>)}</ul>}
    </div>
  );
  if (!night) return <main className="page">{alert ?? <p role="status">Working out tonight's routes...</p>}
    {problem && <button className="primary" onClick={() => run(() => store.current!.open())}>Try again</button>}</main>;

  const plan = night.plan;
  const option = plan?.options.find((o) => o.key === (shown || plan.best)) ?? plan?.options[0];
  const who = night.orders.find((o) => o.code === person) ?? night.orders[0];
  const sent: Record<string, typeof night.steps> = {};
  for (const s of night.steps) (sent[s.van] ??= []).push(s);

  return (
    <main className="page">
      <header className="top">
        <div>
          <h1>The cleaner is late. What do tonight's vans do?</h1>
          <p>For the dispatcher of a laundry pickup and delivery service. Compare three ways to run the night, send one to the vans,
            and keep it right when a customer, the cleaner or a van without signal changes something.</p>
        </div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>

      <section className="problem">
        <h2>{headline(night)}</h2>
        <p>It is {night.clock}. The vans leave at {night.leaves} and finish by {night.ends}.</p>
        <div className="partners">
          {night.partners.map((p) => <PartnerTime key={`${p.name}${p.ready}`} name={p.name} ready={p.ready} late={p.late} bags={p.bags}
            disabled={busy || night.started} onSet={async (ready) => {
              if (await act("partner", { partner: p.name, ready })) await act("options");
            }} />)}
          <button aria-expanded={own !== null} onClick={() => setOwn(own === null ? sample.current : null)}>Use my own orders</button>
        </div>
      </section>

      {own !== null && (
        <form className="card" onSubmit={async (e) => { e.preventDefault(); if (await act("orders", { csv: own, hub })) { setOwn(null); setShown(""); setRound(round + 1); } }}>
          <h3>Tonight's orders</h3>
          <p>One line for each order, up to 24. A bag is written what@partner. "part" says whether the customer takes the ready bags first. Use invented names.</p>
          <label>Orders<textarea rows={9} maxLength={20000} value={own} onChange={(e) => setOwn(e.target.value)} spellCheck={false} /></label>
          <label>Hub as lat, lon<input value={hub} maxLength={60} onChange={(e) => setHub(e.target.value)} /></label>
          <div className="row"><button className="primary" disabled={busy || !own.trim()}>Work out these orders</button><button type="button" onClick={() => setOwn(null)}>Close</button></div>
        </form>
      )}
      {alert}

      {plan && option && (
        <section className="card">
          <div className="bar"><h3>{night.applied ? "Options worked out at" : "Tonight's options, worked out at"} {plan.made_at}</h3>
            <button disabled={busy || night.started} onClick={() => act("options")}>Work out again</button></div>
          {plan.changed.length > 0 && <div className="stale"><b>Out of date.</b> {plan.changed.join(". ")}.</div>}
          <div className="scroll">
            <table>
              <thead><tr><th>Option</th><th>In full tonight</th><th>Part tonight</th><th>Moved to tomorrow</th><th>Last van back</th><th /></tr></thead>
              <tbody>{plan.options.map((o) => (
                <tr key={o.key} className={o.key === option.key ? "on" : ""}>
                  <td><button className="link" aria-pressed={o.key === option.key} onClick={() => setShown(o.key)}>{o.title}</button>{o.key === plan.best && <span className="tag">Best</span>}</td>
                  <td data-l="In full tonight"><span><b>{o.kept}</b> of {o.of}</span></td><td data-l="Part tonight">{o.partial.join(", ") || "none"}</td><td data-l="Moved to tomorrow">{o.moved.join(", ") || "none"}</td><td data-l="Last van back">{o.back}</td>
                  <td>{night.applied === o.key ? <span className="tag sent">With the vans</span>
                    : <button className={o.key === plan.best ? "primary" : ""} disabled={busy || night.started} onClick={() => act("dispatch", { plan: plan.number, option: o.key })}>Send to the vans</button>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p>{why(option, plan.options)}</p>
          {night.applied ? <><h3>Routes with the vans</h3><Timeline night={night} vans={sent} /></>
            : <><h3>Routes for: {option.title.toLowerCase()}</h3><Timeline night={night} vans={option.vans} /></>}
          <p className="legend"><i className="k1" /> window promised to the customer <i className="k2" /> stop <i className="k3" /> stop that waits for late bags <i className="k4" /> at the hub</p>
        </section>
      )}

      <div className="phones" key={round}>
        <section className="phone">
          <h3>The customer's phone</h3>
          <label>Customer<select value={who.code} onChange={(e) => setPerson(e.target.value)}>
            {night.orders.map((o) => <option key={o.code} value={o.code}>{o.code} {o.customer}{o.late ? ", late bags" : ""}</option>)}</select></label>
          <p className="bubble" aria-live="polite">{customerMessage(night, who.code)}</p>
          <ul className="bags">{who.bags.map((b, i) => <li key={i}>{b.what}<small>{b.place === "customer" ? "with you" : b.place === "van" ? "on the van" : `from ${b.partner}${b.late ? ", late" : ""}`}</small></li>)}</ul>
          {who.delivered_at ? null : who.evening === "tonight" ? <button disabled={busy} onClick={() => act("customer", { order: who.code, wish: "tomorrow" })}>Not home, bring it tomorrow</button>
            : <button disabled={busy} onClick={() => act("customer", { order: who.code, wish: "tonight" })}>Tonight is fine again</button>}
          {!who.part_ok && who.bags.length > 1 && who.late && !night.applied && <button disabled={busy} onClick={() => act("customer", { order: who.code, wish: "part" })}>Bring what is ready first</button>}
        </section>
        <VanPhone night={night} busy={busy} onScans={async (van, scans) => (await act("scans", { van, scans }))?.results ?? null} />
        <section className="phone log">
          <h3>What happened</h3>
          <ol>{night.log.map((l, i) => <li key={night.log.length - i}><span>{l.at}</span><div><b>{l.who}</b> {l.text}</div></li>)}</ol>
        </section>
      </div>
      <footer>The town, customers and cleaners are invented. The clock is simulated. Each visitor has a night of their own.</footer>
    </main>
  );
}

function why(o: Option, all: Option[]): string {
  const cost = [o.moved.length && `${o.moved.length} ${o.moved.length === 1 ? "order moves" : "orders move"} to tomorrow`,
    o.partial.length && `${o.partial.length} ${o.partial.length === 1 ? "customer gets" : "customers get"} only the ready bags`].filter(Boolean).join(" and ");
  const reason = all.length === 1 ? "No bags are late, so the vans just go."
    : o.key === "go" ? "The vans keep the early windows, but the late bags stay behind."
      : o.key === "hold" ? "Every bag is on board, but the wait uses up the early windows."
        : "A van serves the early windows first, drives back once for the late bags, then serves the rest.";
  return `${reason} ${cost ? `Cost: ${cost}.` : "Every order goes out in full."}${o.complete ? "" : " There are too many routes to try them all, so these are the best ones found."}`;
}

function PartnerTime({ name, ready, late, bags, disabled, onSet }: {
  name: string; ready: string; late: boolean; bags: number; disabled: boolean; onSet: (t: string) => void;
}) {
  const [v, setV] = useState(ready);
  return (
    <form className={`partner${late ? " late" : ""}`} onSubmit={(e) => { e.preventDefault(); if (v && v !== ready) onSet(v); }}>
      <label><span>{name}, {bags} {bags === 1 ? "bag" : "bags"} at the hub by</span><input inputMode="numeric" maxLength={5} placeholder="18:30" value={v} disabled={disabled} onChange={(e) => setV(e.target.value)} /></label>
      <button disabled={disabled || !v.trim() || v === ready}>Set</button>
    </form>
  );
}
