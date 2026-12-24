import { useEffect, useRef, useState } from "react";
import { post, Refused } from "./api";
import { Facts } from "./Facts";
import { PlanTable } from "./PlanTable";
import { TeamHours } from "./TeamHours";
import { OwnList } from "./OwnList";
import { difference, hours, load, money, save, shortText, signed, verdict, type Inputs, type Plan } from "./plan";

interface Sample { inputs: Inputs; model: boolean }
const store = () => { try { return window.localStorage; } catch { return { getItem: () => null, setItem() {}, removeItem() {} }; } };

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [inputs, setInputs] = useState<Inputs | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [before, setBefore] = useState<{ plan: Plan; what: string } | null>(null);
  // The facts the shown plan was made from, so that a comparison waits for the new plan and fits it.
  const [planned, setPlanned] = useState<Inputs | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [round, setRound] = useState(0);
  const [note, setNote] = useState<{ text: string; by: string } | null>(null);
  const [writing, setWriting] = useState(false);
  const [copied, setCopied] = useState("");
  const [past, setPast] = useState<Inputs | null>(null);
  const what = useRef("");
  const good = useRef<Plan | null>(null);
  const top = useRef<HTMLElement>(null);
  const show = useRef(false);

  // On a phone the button pressed is far below the answer, so the page goes to the answer.
  useEffect(() => {
    if (!show.current || busy) return;
    show.current = false;
    const at = top.current?.getBoundingClientRect().top ?? 0;
    if (error) window.scrollTo(0, 0);
    else if (at < 0 || at > window.innerHeight * 0.6) top.current?.scrollIntoView();
  }, [plan, error, busy]);

  useEffect(() => {
    fetch("/api/sample").then((r) => { if (!r.ok) throw new Error(); return r.json(); })
      .then((s: Sample) => { setSample(s); setInputs((now) => now ?? load(store()) ?? s.inputs); setError(""); })
      .catch(() => { setBusy(false); setError("The server did not answer. Press Try again."); });
  }, [round]);

  useEffect(() => {
    if (!inputs) return;
    const stop = new AbortController();
    setBusy(true);
    setNote(null);
    setCopied("");
    // A short wait, so that typing a number asks once and not for each digit.
    const timer = setTimeout(() => {
      post<Plan>("/api/plan", inputs, stop.signal).then((p) => {
        if (what.current && good.current) setBefore({ plan: good.current, what: what.current });
        what.current = "";
        good.current = p;
        setPlan(p);
        setPlanned(inputs);
        setError("");
        setBusy(false);
      }).catch((e) => {
        if (stop.signal.aborted) return;
        setError(e instanceof Refused ? e.message : "Something went wrong. Press Try again.");
        setBusy(false);
      });
    }, good.current ? 250 : 0);
    return () => { clearTimeout(timer); stop.abort(); };
  }, [inputs, round]);

  const change = (part: Partial<Inputs>, words: string, goToAnswer = true) => {
    show.current = goToAnswer;
    setBusy(true);
    what.current = words;
    const next = { ...inputs!, ...part };
    setPast(inputs);
    save(store(), next);
    setInputs(next);
  };
  const reset = () => {
    show.current = true;
    setBusy(true);
    save(store(), null);
    what.current = "The sample data";
    setPast(inputs);
    setInputs(structuredClone(sample!.inputs));
  };
  const undo = () => {
    show.current = true;
    setBusy(true);
    save(store(), past);
    what.current = "The plan before the last change";
    setInputs(past);
    setPast(null);
  };
  const writeNote = () => {
    setWriting(true);
    post<{ text: string; by: string }>("/api/note", inputs).then(setNote).catch(() => setNote({ text: "", by: "The note could not be written. Press “Write the note” again." })).finally(() => setWriting(false));
  };

  const diff = before && plan ? difference(before.plan, plan) : null;
  const team = inputs?.people.length ?? 0;
  return (
    <>
      <header>
        <p className="kicker">Six-month plan for a head of IT. It opens with an invented company.</p>
        <h1>What IT builds, buys and stops with the {team === 1 ? "one person" : `${team || "few"} people`} it has</h1>
        <p className="lead">Fixed dates for security and audit come first. The rest is chosen for the staff hours it gives back, inside the hours and money you have. A vendor gets no health records before it has signed. <b>Press a change below and see what moves.</b></p>
      </header>

      {error && <p className="error" role="alert">{error} <button className="quiet" onClick={() => setRound((r) => r + 1)}>Try again</button>{sample && inputs && !plan && <> <button className="quiet" onClick={reset}>Reset sample data</button></>}</p>}
      {!inputs || !plan ? !error && <p>Working out the plan…</p> : (
        <>
          <section ref={top} className={`verdict ${plan.fits ? "" : "short"}`} aria-live="polite" aria-busy={busy}>
            {busy && <span className="working">Working out the new plan…</span>}
            {plan.fits ? (
              <>
                <h2>{verdict(plan)}.{plan.choices.some((c) => c.due) && " Every fixed date is kept."}</h2>
                <p>
                  <b>{hours(plan.hours_back_at_end)}</b> staff hours a month back when all is live. Worth <b>{money(plan.value)}</b> over twelve months against changing nothing.
                  {" "}<b>{money(plan.spend)}</b> of {money(inputs.budget)} extra money used{plan.contractor_cost > 0 && <>, <b>{money(plan.contractor_cost)}</b> of it on a contractor</>}.
                  {!plan.proven_best && " The search stopped at its time limit, so a better plan may exist."}
                </p>
              </>
            ) : (
              <>
                <h2>The fixed dates cannot be kept with this team and this money.</h2>
                {plan.shortages.length > 0 && <p>Short: <b>{shortText(plan)}</b>.</p>}
                {plan.money_short > 0 && <p>Over the budget by <b>{money(plan.money_short)}</b>.</p>}
                {plan.impossible.length > 0 && <p>No option makes the date for: <b>{plan.impossible.join("; ")}</b>.</p>}
                <p>New requests wait until this is settled.{!inputs.contractor && plan.shortages.length > 0 && ` A contractor costs ${money(inputs.contractor_rate)} an hour.`}{inputs.contractor && plan.shortages.length > 0 && " Even the contractor's hours are not enough. Move a date, hire less or stop more."}</p>
                {!inputs.contractor && plan.shortages.length > 0 && <button onClick={() => change({ contractor: true }, "A contractor fills gaps")}>Cover the gap with a contractor</button>}
              </>
            )}
            {diff && (
              <div className="diff">
                {diff.otherList ? <p><b>{before!.what}</b> {plan.choices.length === 1 ? "has 1 request" : `has ${plan.choices.length} requests`}. This is a new plan, so it is not compared with the last one.</p> : <p><b>{before!.what}:</b> {before!.plan.fits && plan.fits ? `${signed(diff.value)} over twelve months.` : ""} {diff.moved.length === 0 && (diff.shifted ? "No decision changes, only dates." : "The plan stays the same.")}</p>}
                {diff.moved.length > 0 && <ul>{diff.moved.map((m) => <li key={m.title}><b>{m.title}</b>: {m.was} → {m.now}</li>)}</ul>}
                {diff.moved.length > 0 && diff.shifted > 0 && <p className="dim">{diff.shifted} more {diff.shifted === 1 ? "keeps its decision but moves" : "keep their decision but move"} in time.</p>}
                {past && <button className="quiet" onClick={undo}>Undo this change</button>}
              </div>
            )}
          </section>

          <Facts inputs={inputs} busy={busy} change={change} reset={reset} />
          <PlanTable plan={plan} inputs={planned ?? inputs} busy={busy} />
          <TeamHours plan={plan} />

          <section aria-labelledby="note">
            <h2 id="note">Note to leadership</h2>
            <p className="dim">The plan in plain words, ready to send.{sample?.model ? " A language model may reword it. Code checks its numbers and names." : ""}</p>
            <div className="row">
              <button disabled={writing || busy} onClick={writeNote}>{writing ? "Writing…" : "Write the note"}</button>
              {note?.text && <button className="quiet" onClick={() => navigator.clipboard.writeText(note.text).then(() => setCopied("Copied."), () => setCopied("The browser refused. Select the text and copy it."))}>Copy the note</button>}
              <span role="status" className="dim">{copied}</span>
            </div>
            {note && <div className="note"><p className="dim">{note.by}</p><p className="text">{note.text}</p></div>}
          </section>

          <OwnList inputs={inputs} busy={busy} change={change} />
        </>
      )}
      <footer>The sample company, its team, its requests and its figures are invented. Your changes stay in this browser and are sent to the server only to work out the plan. It keeps nothing.</footer>
    </>
  );
}
