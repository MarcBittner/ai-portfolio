import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { fullDay, monthDay } from "./days";
import { LineCard } from "./LineCard";
import { PaperView } from "./PaperView";
import { STEPS, Tour } from "./Tour";
import type { Line, Matter, Paper, Session, Totals } from "./types";

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [matter, setMatter] = useState<Matter | null>(null);
  const [totals, setTotals] = useState<Totals | null>(null);
  const [paper, setPaper] = useState<{ paper: Paper; words: string } | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState<number | null>(null);

  const load = useCallback(async (s: Session) => {
    setSession(s);
    setMatter(await api.matter(s));
  }, []);

  const run = useCallback(async (job: () => Promise<void>) => {
    setBusy(true);
    setProblem("");
    try {
      await job();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    run(async () => {
      await load(await api.session());
      setTotals(await api.totals());
    });
  }, [load, run]);

  if (!matter || !session) return <main><p>{problem || "Loading…"}</p></main>;

  const update = (job: () => Promise<Matter>) =>
    run(async () => {
      try {
        setMatter(await job());
      } catch (e) {
        // Another tab may have moved a day: show what holds now, and keep the reason on screen.
        setMatter(await api.matter(session));
        throw e;
      }
    });
  const approve = (lines: Line[], day?: string) =>
    update(() => api.approve(session, lines.map((l) => ({ line_id: l.id, fingerprint: l.fingerprint, day }))));
  const open = (id: string, words = "") => run(async () => setPaper({ paper: await api.paper(session, id), words }));

  const a = matter.firm === "A";
  const waiting = matter.lines.filter((l) => !l.approved && l.day);
  const stopped = matter.lines.filter((l) => l.stopped);
  const next = () => {
    if (step === 0 && a && !matter.found) update(() => api.find(session)).then(() => setStep(1));
    else setStep((s) => Math.min((s ?? 0) + 1, STEPS.length - 1));
  };

  return (
    <main className={step === null ? "" : "touring"}>
      <header>
        <button id="firm" disabled={busy} onClick={() => run(async () => load(await api.switchFirm()))}
          title="A demo switch, not a sign-in">
          Signed in: Firm {matter.firm} ⇄
        </button>
        <button disabled={busy} onClick={() => run(async () => { setStep(null); await load(await api.reset()); })}>
          Reset sample data
        </button>
        <button disabled={busy} title="Starts over with the sample data" onClick={() => run(async () => {
          let fresh = await api.reset();
          if (fresh.firm === "B") fresh = await api.switchFirm();
          await load(fresh);
          setStep(0);
        })}>
          Tour
        </button>
      </header>
      <h1>The other side sent papers. What is due, and by when?</h1>
      <p className="lead">An AI reads the email and its two attachments; code counts each date by the federal court
        rules; a lawyer approves.</p>
      <p className="who">
        {a ? "You are a lawyer at Firm A, acting for Rosa Delmar against a trucking company."
          : "You are a lawyer at Firm B, acting for the trucking company in the same case."}
        {" "}Today is Friday, January 15, 2027, 9:00 AM.
      </p>
      {problem && <p className="problem" role="alert">{problem}</p>}

      <section id="papers" className="card">
        {matter.email ? (
          <>
            <div className="meta">{matter.email.from} · {matter.email.sent}</div>
            <strong>{matter.email.subject}</strong>
          </>
        ) : <strong>Your papers in case {matter.case}</strong>}
        <div className="files">
          {matter.papers.map((p) => <button key={p.id} className="file" onClick={() => open(p.id)}>📎 {p.label}</button>)}
        </div>
      </section>

      {a && !matter.found && (
        <>
          <button className="main big" disabled={busy} onClick={() => update(() => api.find(session))}>Find the dates</button>
          <p className="out">You get each due day, what to do, and the sentence it comes from.</p>
        </>
      )}

      {matter.found && (
        <>
          {stopped.map((l) => (
            <section key={l.id} id="stopped" className="stopped">
              <strong>Stopped: the AI read {monthDay(l.stopped!.ai)}. The rule gives {fullDay(l.stopped!.rule)}.</strong>
              {l.stopped!.planted ? (
                <>
                  <p>The AI added three days for delivery by email. That was the rule until December 1, 2016; since
                    then only mail, leaving the paper with the clerk, and some other agreed ways get them.</p>
                  <p className="planted">This mistake was planted for the demo.</p>
                </>
              ) : <p>Code counted the date again from the quoted words. Only the counted day is on the list.</p>}
            </section>
          ))}
          {a && (
            <div id="menu" className="menu">
              <label htmlFor="next">What arrives next?</label>
              <select id="next" value="" disabled={busy || matter.next.every((n) => n.arrived)}
                onChange={(e) => e.target.value && update(() => api.arrive(session, e.target.value))}>
                <option value="">
                  {matter.next.every((n) => n.arrived) ? "All three have arrived" : matter.next.some((n) => n.arrived) ? "Nothing more yet" : "Nothing yet"}
                </option>
                {matter.next.map((n) => (
                  <option key={n.key} value={n.key} disabled={n.arrived}>{n.label}{n.arrived ? " (arrived)" : ""}</option>
                ))}
              </select>
            </div>
          )}
          {matter.change && <p className="change" role="status">{matter.change}</p>}
          <ol className="lines">
            {matter.lines.map((l) => (
              <LineCard key={l.id} line={l} busy={busy} approve={(day) => approve([l], day)}
                open={() => open(l.sentence!.paper_id, l.sentence!.words)} />
            ))}
          </ol>
          {a && (
            <button className="main" disabled={busy || !waiting.length} onClick={() => approve(waiting)}>
              {!waiting.length ? "All dates are approved"
                : waiting.length === matter.lines.length && waiting.length === 5 ? "Approve all five"
                  : `Approve the ${waiting.length} still open`}
            </button>
          )}
          {a && totals && (
            <p className="score">
              {totals.bundles} test bundles, {totals.dates} dates: the AI’s own dates were wrong {totals.ai_wrong} times;
              wrong dates that reached the lawyer as settled: {totals.settled_wrong}; right dates held back for no
              reason: {totals.held_back}.
              {totals.other > 0 && ` Other misses: ${totals.other}.`}
            </p>
          )}
          {a && <p className="meta">Readings recorded on {matter.recorded_on} by a Claude model; counting and checks run live.</p>}
          {a && matter.notes.length > 0 && (
            <details className="notes">
              <summary>Sentences that changed nothing ({matter.notes.length})</summary>
              {matter.notes.map((n) => (
                <p key={n.paper_id + n.words}>
                  <button className="quote" onClick={() => open(n.paper_id, n.words)}>“{n.words}”</button> {n.why}
                </p>
              ))}
            </details>
          )}
        </>
      )}
      <footer>Firms, people, the case and the papers are made up. Not legal advice. Federal rules only; a court’s own
        local rules are not covered.</footer>
      {paper && <PaperView paper={paper.paper} words={paper.words} close={() => setPaper(null)} />}
      {step !== null && <Tour step={step} next={next} close={() => setStep(null)} />}
    </main>
  );
}
