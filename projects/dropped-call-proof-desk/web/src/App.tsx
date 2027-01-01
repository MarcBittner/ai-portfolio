import { useCallback, useEffect, useRef, useState } from "react";
import { evidencePath, openTicket, replay, start } from "./api";
import { CallView, Tag } from "./CallView";
import { Change } from "./Change";
import { OwnCapture } from "./OwnCapture";
import type { Call, Kind, Review, Settings } from "./types";

const EVIDENCE: { kind: Kind; label: string }[] = [
  { kind: "outside", label: "Capture outside the firewall" }, { kind: "sbc", label: "Capture at the SBC" },
  { kind: "firewall", label: "Firewall log" }, { kind: "contacts", label: "Contact record" }, { kind: "flow", label: "Contact flow log" },
];
const RESULT = { fixed: "fixed", same: "", worse: "new fault", theirs: "" };

const place = () => window.location.hash.slice(1);

export function App() {
  const [today, setToday] = useState<Settings | null>(null);
  const [form, setForm] = useState<Settings | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [where, setWhere] = useState(place);
  const [withChange, setWithChange] = useState(false);
  const [left, setLeft] = useState<Kind[]>([]);
  const [call, setCall] = useState<Call | null>(null);
  const [callError, setCallError] = useState("");
  const [changeError, setChangeError] = useState("");
  const [startError, setStartError] = useState("");
  const [busy, setBusy] = useState(false);
  const round = useRef(0);
  const ticketTop = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    const mine = ++round.current;
    setStartError("");
    setChangeError("");
    try {
      const { settings } = await start();
      const first = await replay(settings);
      if (mine !== round.current) return;
      setToday(settings);
      setForm(settings);
      setReview(first);
      setBusy(false);
    } catch (e) {
      if (mine === round.current) setStartError(e instanceof Error ? e.message : "The desk did not answer.");
    }
  }, []);
  useEffect(() => void load(), [load]);
  useEffect(() => {
    const moved = () => { setWhere(place()); setLeft([]); };
    window.addEventListener("hashchange", moved);
    return () => window.removeEventListener("hashchange", moved);
  }, []);

  const own = where === "own";
  const ticket = review?.tickets.find((t) => t.id === where) ?? review?.tickets[0];
  const id = ticket?.id;
  const changed = !!review && review.state !== "none";
  const settings = withChange && changed ? review.settings : today;
  useEffect(() => {
    if (!id || !settings || own) return;
    const stop = new AbortController();
    setCallError("");
    openTicket(id, settings, left, stop.signal).then(setCall, (e: Error) => { if (!stop.signal.aborted) setCallError(e.message); });
    return () => stop.abort();
  }, [id, settings, left, own]);

  const go = (to: string) => { setWithChange(false); window.location.hash = to; };
  const run = async (next: Settings) => {
    const mine = ++round.current;
    setBusy(true);
    setChangeError("");
    try {
      const answer = await replay(next);
      if (mine === round.current) { setReview(answer); setForm(answer.settings); }
    } catch (e) {
      if (mine === round.current) setChangeError(e instanceof Error ? e.message : "The replay failed.");
    }
    if (mine === round.current) setBusy(false);
  };
  const reset = () => { setWithChange(false); setLeft([]); window.location.hash = "refresh"; void load(); };
  const stale = !!review && !!form && JSON.stringify(form) !== JSON.stringify(review.settings);

  const evidence = ticket && (
    <fieldset className="evidence">
      <legend>Evidence in use. Take one away and see what can still be proven.</legend>
      {EVIDENCE.map(({ kind, label }) => (
        <span key={kind}>
          <label><input type="checkbox" checked={!left.includes(kind)}
            onChange={(e) => setLeft(e.target.checked ? left.filter((k) => k !== kind) : [...left, kind])} /> {label}</label>
          {!withChange && <a href={evidencePath(ticket.id, kind)} download aria-label={`Download: ${label}`}>Download</a>}
        </span>
      ))}
    </fieldset>
  );

  return (
    <>
      <header>
        <div>
          <h1>Who dropped the call?</h1>
          <p>For the engineer who runs the phones. Six tickets say “the call dropped”, and every system gives its own story.
            This desk compares packet captures from both sides of your firewall and names the owner, with proof.</p>
          <p><b>Press a ticket to read its proof. Then put the repair in the form and replay the calls.</b></p>
          <p className="quiet">Dropped call proof desk. All calls, offices and numbers are invented. In this sample company the calls reach Amazon Connect through its own SBC.</p>
        </div>
        <nav aria-label="Screens">
          <button type="button" aria-pressed={!own} onClick={() => go(id ?? "refresh")}>Six tickets</button>
          <button type="button" aria-pressed={own} onClick={() => go("own")}>Your own capture</button>
          <button type="button" className="plain" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {startError && <p className="error" role="alert">{startError} <button type="button" onClick={() => void load()}>Try again</button></p>}
      <div hidden={!own}><OwnCapture /></div>
      {!own && !review && !startError && <p className="wait">Reading the captures…</p>}
      {!own && review && ticket && form && today && (
        <main>
          <div className="desk">
            <ol className="tickets" aria-label="Tickets">
              {review.tickets.map((t) => (
                <li key={t.id}>
                  <button type="button" aria-pressed={t.id === id} onClick={() => {
                    go(t.id);
                    if (window.innerWidth <= 900) ticketTop.current?.scrollIntoView({ behavior: "smooth" });
                  }}>
                    <small>{t.at.slice(11, 16)} UTC, {t.line}</small>
                    <b>{t.title}</b>
                    <span><Tag owner={t.before.owner} status={t.before.status} name={t.before.owner_name} />
                      {changed && RESULT[t.result] && <em className={`result ${t.result}`}>{RESULT[t.result]}</em>}</span>
                  </button>
                </li>
              ))}
            </ol>
            <div className="ticket" ref={ticketTop}>
              <p className="told"><b>Ticket {ticket.ticket}, {ticket.line}:</b> “{ticket.told}”</p>
              {changed && (
                <p className="buttons" role="group" aria-label="Which version of the call">
                  <button type="button" aria-pressed={!withChange} onClick={() => setWithChange(false)}>As recorded</button>
                  <button type="button" aria-pressed={withChange} onClick={() => setWithChange(true)}>With your change</button>
                </p>
              )}
              {callError && <p className="error" role="alert">{callError}</p>}
              {!call && !callError && <p className="wait">Reading the captures…</p>}
              {callError && evidence}
              {call && !callError && <CallView call={call} simulated={withChange} evidence={evidence} actions={
                !withChange && call.verdict.status === "proven" && Object.keys(call.fix_settings ?? {}).length > 0 && (
                  <button type="button" className="main" onClick={() => {
                    setForm({ ...today, ...call.fix_settings, peak_calls: form.peak_calls });
                    document.getElementById("change")?.scrollIntoView({ behavior: "smooth" });
                  }}>Put this repair in the form</button>)} />}
            </div>
          </div>
          <Change form={form} setForm={setForm} review={review} stale={stale} busy={busy} error={changeError} onReplay={() => void run(form)}
            onOpen={(t) => { window.location.hash = t; setWithChange(true); ticketTop.current?.scrollIntoView({ behavior: "smooth" }); }} />
        </main>
      )}
    </>
  );
}
