import { useEffect, useState } from "react";
import { call } from "./api";
import { lanes, type Desk, type Home } from "./view";

const TOUR = [
  { at: "verdict", title: "The morning question", text: "Bookings for five homes came in from three channels. Can every guest be let in?" },
  { at: "queue", title: "Decide each fix", text: "Each problem has one proposed fix and what it costs. Nothing runs until you approve it." },
  { at: "calendar", title: "See the homes", text: "Every approval redraws the calendar. Two bars on top of each other are a double booking." },
  { at: "own", title: "Send a booking", text: "Put a new booking on taken nights and watch the desk catch it." },
  { at: "log", title: "Check what came in", text: "Repeated and out-of-order messages are ignored, and every approval is listed." },
];
const START = { home: "cedar", channel: "Direct", arrive: "3", depart: "5", guests: "2", arrive_time: "16:00" };

function Calendar({ home, days }: { home: Home; days: number }) {
  const rows = lanes(home.bookings);
  const height = Math.max(1, ...rows.map((r) => r.lane + 1));
  return (
    <div className="home">
      <b>{home.name}</b> <small>sleeps {home.sleeps} · ${home.nightly} a night</small>
      <div className="strip" style={{ height: height * 26 + 4 }}>
        {rows.map(({ booking: b, lane, clash }) => (
          <span key={b.ref} className={clash ? "stay clash" : "stay"} title={`${b.ref} (${b.channel}), days ${b.arrive} to ${b.depart}, ${b.guests} guests`}
            style={{ left: `${((b.arrive - 1) / (days - 1)) * 100}%`, width: `${((b.depart - b.arrive) / (days - 1)) * 100}%`, top: lane * 26 + 2 }}>
            {b.ref}
          </span>
        ))}
      </div>
    </div>
  );
}

export function App() {
  const [homes, setHomes] = useState<{ id: string; name: string }[]>([]);
  const [channels, setChannels] = useState<string[]>([]);
  const [added, setAdded] = useState<object[]>([]);
  const [approved, setApproved] = useState<string[]>([]);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [form, setForm] = useState(START);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [sent, setSent] = useState("");
  const [step, setStep] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    call<{ homes: { id: string; name: string }[]; channels: string[] }>("/api/site").then((s) => { setHomes(s.homes); setChannels(s.channels); }).catch((e) => setError(e.message));
    call<Desk>("/api/desk", {}).then(setDesk).catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    if (step !== null) document.getElementById(TOUR[step].at)?.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [step]);

  const load = (nextAdded: object[], nextApproved: string[]) => {
    setBusy(true);
    return call<Desk>("/api/desk", { added: nextAdded, approved: nextApproved })
      .then((d) => { setDesk(d); setAdded(nextAdded); setApproved(nextApproved); setError(""); return d; })
      .finally(() => setBusy(false));
  };
  const approve = (id: string) => load(added, [...approved, id]).catch((e) => setError(e.message));
  const reset = () => { setSent(""); setFormError(""); load([], []).catch((e) => setError(e.message)); };
  const send = () => {
    const n = added.length + 1;
    const ref = `NEW-${n}`;
    const booking = { event_id: `u${n}`, channel: form.channel, ref, version: 1, kind: "booked", home: form.home, arrive: Number(form.arrive), depart: Number(form.depart), guests: Number(form.guests), arrive_time: form.arrive_time };
    load([...added, booking], approved)
      .then((d) => {
        const hit = d.issues.find((i) => i.ref === ref);
        setFormError("");
        setSent(hit ? `${ref} taken in. ${hit.kind}: see the problem list.` : `${ref} taken in with no clash. It is on the calendar.`);
      })
      .catch((e) => { setSent(""); setFormError(e.message); });
  };
  const field = (k: keyof typeof START) => ({ value: form[k], onChange: (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value }) });
  const days = Math.max(15, ...(desk?.homes.flatMap((h) => h.bookings.map((b) => b.depart)) ?? []));
  const mark = (id: string) => (step !== null && TOUR[step].at === id ? "card lit" : "card");

  return (
    <main className={step !== null ? "touring" : ""}>
      <header>
        <h1>Stay turnover and sync desk</h1>
        <p>Bookings from several channels go in, double bookings and short turnovers come out, and a fix runs only when you approve it. The homes, guests, channels and prices are invented.</p>
        <button onClick={() => setStep(0)}>Start the guided tour</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {!desk ? !error && <p>Reading the bookings…</p> : (
        <>
          <section id="verdict" className={`${mark("verdict")} verdict ${desk.clear ? "go" : "stop"}`} aria-live="polite">
            <h2>{desk.clear ? "All clear: every guest has a clean home" : `${desk.issues.length} to decide before guests arrive`}</h2>
            <p>{desk.stays} stays · {desk.blocks} calendar blocks to send to the other channels · ${desk.spent} spent on approved fixes</p>
          </section>

          <section id="queue" className={mark("queue")}>
            <h2>Problems and proposed fixes</h2>
            {!desk.issues.length && <p>Nothing is waiting for you.</p>}
            <ul className="results">
              {desk.issues.map((i) => (
                <li key={i.id} className="bad">
                  <div><b>{i.kind}</b> · {i.home}</div>
                  <div>{i.why}</div>
                  <p><b>Proposed:</b> {i.fix.text}. Cost ${i.fix.cost} <small>({i.fix.how})</small></p>
                  <button disabled={busy} onClick={() => approve(i.id)}>Approve for {i.ref}</button>
                </li>
              ))}
            </ul>
            <button className="plain" onClick={reset}>Start again</button>
          </section>

          <section id="calendar" className={mark("calendar")}>
            <h2>Calendar, days 1 to {days}</h2>
            {desk.homes.map((h) => <Calendar key={h.id} home={h} days={days} />)}
          </section>

          <section id="own" className={mark("own")}>
            <h2>Send a booking</h2>
            <form onSubmit={(e) => { e.preventDefault(); send(); }}>
              <div className="grid">
                <label>Home<select {...field("home")}>{homes.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}</select></label>
                <label>Channel<select {...field("channel")}>{channels.map((c) => <option key={c}>{c}</option>)}</select></label>
                <label>Arrive (day)<input type="number" min={1} max={29} {...field("arrive")} /></label>
                <label>Leave (day)<input type="number" min={2} max={30} {...field("depart")} /></label>
                <label>Guests<input type="number" min={1} {...field("guests")} /></label>
                <label>Arrival time<input type="time" {...field("arrive_time")} /></label>
              </div>
              <button disabled={busy || added.length >= 20}>Send the booking</button>
            </form>
            {formError && <p className="error" role="alert">{formError}</p>}
            {sent && <p role="status"><b>{sent}</b></p>}
          </section>

          <section id="log" className={mark("log")}>
            <h2>What was done</h2>
            {!desk.audit.length && <p>No fix approved yet.</p>}
            <ol>{desk.audit.map((a) => <li key={a.id}>{a.ran ? `Approved: ${a.text} ($${a.cost})` : a.text}</li>)}</ol>
            <details>
              <summary>Messages received ({desk.log.length})</summary>
              <ul className="results">
                {desk.log.map((m, n) => (
                  <li key={n}>{m.channel} · {m.ref} v{m.version} {m.kind}: {m.outcome}</li>
                ))}
              </ul>
            </details>
          </section>
        </>
      )}
      {step !== null && (
        <aside className="tour" role="dialog" aria-label="Guided tour">
          <b>{step + 1} of {TOUR.length}: {TOUR[step].title}</b>
          <p>{TOUR[step].text}</p>
          <div className="row">
            <button className="plain" disabled={step === 0} onClick={() => setStep(step - 1)}>Back</button>
            <button onClick={() => setStep(step === TOUR.length - 1 ? null : step + 1)}>{step === TOUR.length - 1 ? "Finish" : "Next"}</button>
            <button className="plain" onClick={() => setStep(null)}>Close tour</button>
          </div>
        </aside>
      )}
    </main>
  );
}
