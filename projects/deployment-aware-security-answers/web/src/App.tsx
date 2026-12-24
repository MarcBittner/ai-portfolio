import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Deployments, Letters, Questions, Queue } from "./Panels";
import type { Desk } from "./types";
import { headline, nextStep, status } from "./view";

export type Act = (path: string, body?: unknown) => Promise<void>;

export function App() {
  const [customer, setCustomer] = useState("harrow");
  const [desk, setDesk] = useState<Desk | null>(null);
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (id: string) => setDesk(await call<Desk>(`/api/desk?customer=${id}`)), []);

  useEffect(() => {
    load(customer).catch((e: Error) => setMessage({ text: e.message, bad: true }));
  }, [customer, load]);

  const act: Act = async (path, body) => {
    setBusy(true);
    try {
      const done = await call<{ message: string }>(path, "POST", body);
      setMessage({ text: done.message, bad: false });
    } catch (e) {
      setMessage({ text: (e as Error).message, bad: true });
    }
    // Reload after a refusal too: another visitor may have changed the shared sample.
    await load(customer).catch(() => undefined);
    setBusy(false);
  };

  if (!desk) return <main><p>{message?.text ?? "Loading"}</p></main>;
  const c = desk.customer;
  const step = nextStep(c);
  const base = `/api/customers/${c.id}`;

  return (
    <main>
      <header>
        <div>
          <strong>Security review desk</strong>
          <span className="muted"> {desk.today} 2027. {desk.customers.length} customers in review. {desk.library} approved answers. Invented data.</span>
        </div>
        <div className="row">
          <button className="quiet" disabled={busy} onClick={() => act("/api/next-day")}>Next working day</button>
          <button className="quiet" disabled={busy} onClick={() => act("/api/reset")}>Reset sample data</button>
        </div>
      </header>

      <nav aria-label="Customers in review">
        {desk.customers.map((x) => {
          const s = status(x);
          return (
            <button key={x.id} className="customer" aria-pressed={x.id === c.id} onClick={() => { setCustomer(x.id); setMessage(null); }}>
              <strong>{x.name}</strong>
              <span>{x.model}</span>
              <span>{x.review_passed ? "Review was" : "Review"} {x.review}</span>
              <span className={`badge ${s.tone}`}>{s.text}</span>
            </button>
          );
        })}
      </nav>

      <section className="lead">
        <p className="muted">{c.kind}. Deployment: <strong>{c.model}</strong>. {c.review_name} on <strong>{c.review}</strong>.</p>
        <h1>{headline(c)}</h1>
        {step ? <p>{step.why}</p> : <p>{c.fails.length ? "No deployment meets every rule. One rule has to be discussed with the customer." : c.waiting ? "Press Next working day to let the teams finish." : "Nothing is open."}</p>}
        {c.late > 0 && <p className="warnline">{c.late === 1 ? "1 answer" : `${c.late} answers`} will not be done in time for the review. See Waiting on other teams.</p>}
        {step && <button className="big" disabled={busy} onClick={() => act(`${base}/${step.path}`, step.body)}>{step.label}</button>}
      </section>

      <div className="columns">
        <Questions c={c} busy={busy} act={act} queue={desk.queue} />
        <div>
          <Deployments c={c} busy={busy} act={act} />
          <Queue queue={desk.queue} current={c.id} busy={busy} act={act} />
          <Letters key={`${c.id}-${c.letters.length}`} c={c} />
        </div>
      </div>

      <div className={`message ${message?.bad ? "bad" : ""}`} role="status" hidden={!message}>
        <span>{message?.text}</span>
        <button className="quiet" onClick={() => setMessage(null)}>Close</button>
      </div>
    </main>
  );
}
