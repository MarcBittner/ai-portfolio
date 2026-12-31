import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { initial, rank, replay, stats, step, TOUR, VISITS, type Action, type Offer, type State } from "./desk.ts";

function OfferCard({ s, o, act }: { s: State; o: Offer; act: (a: Action) => void }) {
  const [message, setMessage] = useState(o.message);
  const [reply, setReply] = useState("");
  const p = s.patients.find((x) => x.id === o.patientId)!;
  const answer = (text: string) => act({ type: "reply", offerId: o.id, text });
  const texted = !["draft", "needs manager", "closed"].includes(o.status);
  return (
    <article className="card">
      <p><strong>{p.name}</strong> <span className="tag">{o.status}</span></p>
      {o.status === "needs manager" && <>
        <p>Held because: {o.needs.join("; ")}.</p>
        <button onClick={() => act({ type: "approve", offerId: o.id })}>Approve as manager</button>
      </>}
      {o.status === "draft" && <>
        <label>Message<textarea rows={4} value={message} onChange={(e) => setMessage(e.target.value)} /></label>
        <button onClick={() => act({ type: "send", offerId: o.id, message })}>Send text</button>
      </>}
      {(o.status === "draft" || o.status === "needs manager") && <button className="plain" onClick={() => act({ type: "discard", offerId: o.id })}>Discard draft</button>}
      {texted && <>
        <p className="bubble">{o.message}</p>
        <p className="note">Play the patient:</p>
        <div className="row">
          {["Yes", "No", "Yes, but can I come at 11:30?", "STOP"].map((t) => <button key={t} className="plain" onClick={() => answer(t)}>{t}</button>)}
          {o.status === "sent" && <button className="plain" onClick={() => act({ type: "expire", offerId: o.id })}>No answer for 30 min</button>}
        </div>
        <form className="row" onSubmit={(e) => { e.preventDefault(); answer(reply); setReply(""); }}>
          <label>Or type a reply<input value={reply} onChange={(e) => setReply(e.target.value)} /></label>
          <button className="plain">Receive</button>
        </form>
      </>}
      {o.status === "with a person" && <div className="row">
        <button onClick={() => act({ type: "staff", offerId: o.id, book: true })}>Book after speaking to them</button>
        <button className="plain" onClick={() => act({ type: "staff", offerId: o.id, book: false })}>Close the offer</button>
      </div>}
    </article>
  );
}

function App() {
  const [s, setS] = useState(initial);
  const [slotId, setSlot] = useState("s1");
  const [tour, setTour] = useState(-1);
  const [gap, setGap] = useState("3");
  const [above, setAbove] = useState("1000");
  const [insurance, setInsurance] = useState(true);
  const [name, setName] = useState("");
  const [visit, setVisit] = useState("Cleaning");
  const [sms, setSms] = useState(true);
  const [round, setRound] = useState(0);

  const act = (a: Action) => setS((prev) => step(prev, a));
  const reset = () => { setS(initial()); setSlot("s1"); setGap("3"); setAbove("1000"); setInsurance(true); setTour(-1); setRound((n) => n + 1); };
  const go = (i: number) => {
    const next = replay(i);
    reset();
    setS(next);
    setTour(i);
    setSlot(next.offers.at(-1)?.slotId ?? "s1");
  };
  useEffect(() => {
    if (tour >= 0) document.getElementById(TOUR[tour]!.target)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [tour]);

  const slot = s.slots.find((x) => x.id === slotId)!;
  const ranked = rank(s, slotId);
  const allowed = ranked.filter((r) => !r.blocked.length);
  const offers = s.offers.filter((o) => o.slotId === slotId).reverse();
  const n = stats(s);
  const nameOf = (id: string) => s.patients.find((p) => p.id === id)!.name;

  return (
    <>
      <header>
        <h1>Open Chair Desk</h1>
        <p>A patient cancels. Find who on the waitlist can take the time, text them with a person's approval, and book only a clear yes.</p>
        <p className="note">A demo with made-up patients, offices and prices. No text is really sent and no AI model is called: fixed rules do the ranking and read the replies. Nothing is saved.</p>
        <div className="row">
          <button onClick={() => go(0)}>Take the guided tour</button>
          <button className="plain" onClick={reset}>Start over</button>
        </div>
      </header>
      <main>
        {s.error && <p className="error" role="alert">{s.error}</p>}
        <section id="s-slots">
          <h2>1. Today's openings</h2>
          <div className="grid">
            {s.slots.map((x) => (
              <button key={x.id} className={x.id === slotId ? "slot on" : "slot"} aria-pressed={x.id === slotId} onClick={() => { setSlot(x.id); setS((v) => ({ ...v, error: "" })); }}>
                <strong>{x.at}</strong> {x.office}<br />{x.chair} chair, {x.minutes} min<br />
                <span className="tag">{x.bookedBy ? `filled: ${nameOf(x.bookedBy)}` : `open, ${x.cancelledBy} cancelled`}</span>
              </button>
            ))}
          </div>
        </section>
        <section id="s-offer">
          <h2>2. Offer for {slot.at}</h2>
          {offers.length === 0 && <p>No text drafted yet. Choose someone below.</p>}
          {offers.map((o) => <OfferCard key={`${round}-${tour}-${o.id}`} s={s} o={o} act={act} />)}
        </section>
        <section id="s-who">
          <h2>3. Who can take it</h2>
          {slot.bookedBy && <p>This time is filled.</p>}
          {!slot.bookedBy && allowed.length === 0 && <p>Nobody on the waitlist can take this time under the current rules. See the reasons below, or add someone.</p>}
          {!slot.bookedBy && allowed.map((r, i) => (
            <article className="card" key={r.patient.id}>
              <p><strong>{i + 1}. {r.patient.name}</strong> · {r.patient.visit}</p>
              <p className="note">{r.why}</p>
              {r.needs.length > 0 && <p className="warn">Manager approval: {r.needs.join("; ")}</p>}
              <button onClick={() => act({ type: "draft", slotId, patientId: r.patient.id })}>Draft text</button>
            </article>
          ))}
          <details>
            <summary>Left out, and why ({ranked.length - allowed.length})</summary>
            <ul>{ranked.filter((r) => r.blocked.length).map((r) => <li key={r.patient.id}><strong>{r.patient.name}</strong>: {r.blocked.join("; ")}</li>)}</ul>
          </details>
        </section>
        <section id="s-results">
          <h2>4. Result today</h2>
          <dl className="grid">
            <div><dt>Openings filled</dt><dd>{n.filled} of {s.slots.length}</dd></div>
            <div><dt>Chair minutes recovered</dt><dd>{n.minutes}</dd></div>
            <div><dt>Estimated production</dt><dd>${n.value}</dd></div>
            <div><dt>Texts sent</dt><dd>{n.texts}</dd></div>
          </dl>
        </section>
        <section id="s-rules">
          <h2>5. Practice rules</h2>
          <form onSubmit={(e) => { e.preventDefault(); act({ type: "rules", rules: { minGapDays: gap.trim() ? Number(gap) : NaN, managerAbove: above.trim() ? Number(above) : NaN, managerForInsurance: insurance } }); }}>
            <label>Days between texts to one person<input inputMode="numeric" value={gap} onChange={(e) => setGap(e.target.value)} /></label>
            <label>Manager approval above ($)<input inputMode="numeric" value={above} onChange={(e) => setAbove(e.target.value)} /></label>
            <label className="check"><input type="checkbox" checked={insurance} onChange={(e) => setInsurance(e.target.checked)} /> Unverified insurance needs a manager</label>
            <button>Apply rules</button>
          </form>
        </section>
        <section id="s-add">
          <h2>6. Add to the waitlist</h2>
          <p className="note">Use a made-up name. It stays in this browser tab.</p>
          <form onSubmit={(e) => { e.preventDefault(); act({ type: "add", name, visit, smsOk: sms }); setName(""); }}>
            <label>Name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
            <label>Visit<select value={visit} onChange={(e) => setVisit(e.target.value)}>{Object.keys(VISITS).map((v) => <option key={v}>{v}</option>)}</select></label>
            <label className="check"><input type="checkbox" checked={sms} onChange={(e) => setSms(e.target.checked)} /> Agreed to text messages</label>
            <button>Add person</button>
          </form>
        </section>
        <section id="s-log">
          <h2>7. Who did what</h2>
          <ol className="log" reversed>{[...s.log].reverse().map((e) => <li key={e.at}><span className="tag">{e.who}</span> {e.what}</li>)}</ol>
        </section>
      </main>
      {tour >= 0 && (
        <aside aria-live="polite">
          <p><strong>Step {tour + 1} of {TOUR.length}.</strong> {TOUR[tour]!.text}</p>
          <div className="row">
            {tour < TOUR.length - 1 && <button onClick={() => go(tour + 1)}>Next</button>}
            <button className="plain" onClick={() => setTour(-1)}>Close tour</button>
          </div>
        </aside>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
