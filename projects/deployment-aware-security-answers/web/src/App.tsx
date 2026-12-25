import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Deployments, Letters, Questions, Queue } from "./Panels";
import type { Desk } from "./types";
import { headline, nextStep, status } from "./view";

export type Act = (path: string, body?: unknown) => Promise<void>;

const FIRST = "harrow";
const inAddress = () => decode(location.hash.slice(1)) || FIRST;
const show = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
const pause = (ms: number) => new Promise((done) => setTimeout(done, ms));

function decode(s: string) {
  try { return decodeURIComponent(s); } catch { return ""; }
}

export function App() {
  const [customer, setCustomer] = useState(inAddress);
  const wanted = useRef(customer);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  // Always loads the customer picked last, and drops an answer that comes after another pick.
  const load = useCallback(async () => {
    const id = wanted.current;
    const next = await call<Desk>(`/api/desk?customer=${encodeURIComponent(id)}`);
    if (id === wanted.current) setDesk(next);
  }, []);

  useEffect(() => {
    const onHash = () => { setCustomer(inAddress()); setMessage(null); };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    wanted.current = customer;
    load().catch((e: Error) => {
      if (e.message === "No such customer") location.hash = FIRST;
      else setMessage({ text: e.message, bad: true });
    });
  }, [customer, load]);

  useEffect(() => {
    if (!message || message.bad) return;
    const t = setTimeout(() => setMessage(null), 12_000);
    return () => clearTimeout(t);
  }, [message]);

  const act: Act = async (path, body) => {
    setBusy(true);
    // The next step takes the place of this one, so the second half of a double click must not press it.
    const settled = pause(600);
    try {
      const done = await call<{ message: string }>(path, "POST", body);
      setMessage({ text: done.message, bad: false });
    } catch (e) {
      setMessage({ text: (e as Error).message, bad: true });
    }
    // Reload after a refusal too: the server may have restarted with a fresh sample.
    await load().catch(() => undefined);
    await settled;
    setBusy(false);
  };

  if (!desk) {
    return (
      <main>
        <h1>Security review desk</h1>
        <p>{message?.text ?? "Loading"}</p>
        {message && <button onClick={() => { setMessage(null); load().catch((e: Error) => setMessage({ text: e.message, bad: true })); }}>Try again</button>}
      </main>
    );
  }
  const c = desk.customer;
  const step = nextStep(c);
  const base = `/api/customers/${c.id}`;

  return (
    <main>
      <header>
        <div className="what">
          <strong>Security review desk</strong>
          <span className="muted"> {desk.today} 2027. {desk.customers.length} customers in review. {desk.library} answers in the library. Invented data.</span>
          <p className="purpose">For the architect who answers customers' security questionnaires. A standard answer can be true for one deployment and false for another. This desk finds the false ones before the customer does.</p>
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
            <button key={x.id} className="customer" aria-pressed={x.id === c.id} onClick={() => { location.hash = x.id; }}>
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
        {c.late > 0 && <p className="warnline">{c.late === 1 ? "1 answer" : `${c.late} answers`} will not be done in time for the review. <button className="link" onClick={() => show("teams")}>See Waiting on other teams</button></p>}
        <div className="row">
          {step && <button className="big" disabled={busy} onClick={() => act(`${base}/${step.path}`, step.body)}>{step.label}</button>}
          {c.letters.length > 0 && <button className="link" onClick={() => show("received")}>Read what the customer received</button>}
        </div>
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
