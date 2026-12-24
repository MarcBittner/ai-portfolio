import { useCallback, useEffect, useRef, useState } from "react";
import { type Decision, FIELDS, guards as allGuards, type Guards, type Listing, type Outcome } from "../../server/types";
import { type Job, read, run, start, type Start } from "./api";
import { Run } from "./Run";
import { difference, faultName, GUARD_ORDER, GUARD_WORDS, headline, isBad, STEPS, tally, VERDICTS } from "./words";

export function App() {
  const [first, setFirst] = useState<Start | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [guards, setGuards] = useState<Guards>(allGuards(false));
  const [outcomes, setOutcomes] = useState<Outcome[]>([]);
  const [plain, setPlain] = useState<Outcome | null>(null);
  const [before, setBefore] = useState<Outcome[] | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [draft, setDraft] = useState<{ request: string; listing: Listing } | null>(null);
  const [draftError, setDraftError] = useState("");
  const [reading, setReading] = useState(true);
  const [deciding, setDeciding] = useState(false);
  const turn = useRef(0);
  const last = useRef<Outcome[] | null>(null);
  const top = useRef<HTMLHeadingElement>(null);

  const rehearse = useCallback(async (total: number, job: Job, guards: Guards, compare: boolean) => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    setOutcomes([]);
    setPlain(null);
    if (!compare) last.current = null;
    setBefore(last.current);
    const done: Outcome[] = [];
    try {
      for (let i = -1; i < total; i++) {
        const o = await run(job, guards, i);
        if (mine !== turn.current) return;
        if (i < 0) setPlain(o);
        else {
          done.push(o);
          setOutcomes([...done]);
        }
      }
      last.current = done;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  }, []);

  const reset = useCallback(async () => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    setDraftError("");
    setOpen(null);
    setReading(true);
    setOutcomes([]);
    setPlain(null);
    try {
      const s = await start();
      const reading = await read(s.request);
      if (mine !== turn.current) return;
      const job = { request: s.request, listing: s.listing, reading };
      setFirst(s);
      setJob(job);
      setDraft({ request: s.request, listing: s.listing });
      setGuards(allGuards(false));
      void rehearse(s.scenarios.length, job, allGuards(false), false);
    } catch (e) {
      if (mine !== turn.current) return;
      setError((e as Error).message);
      setBusy(false);
    } finally {
      setReading(false);
    }
  }, [rehearse]);
  useEffect(() => void reset(), [reset]);

  const again = (g: Guards) => {
    setGuards(g);
    if (first && job) void rehearse(first.scenarios.length, job, g, true);
  };

  const decide = async (i: number, decision: Decision) => {
    if (!job) return;
    const mine = turn.current;
    setDeciding(true);
    try {
      const o = await run(job, guards, i, decision);
      if (mine === turn.current) setOutcomes((all) => all.map((x, n) => (n === i ? o : x)));
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
    setDeciding(false);
  };

  const own = async () => {
    if (!draft || !first) return;
    setReading(true);
    setDraftError("");
    try {
      const next = { ...draft, reading: await read(draft.request) };
      setJob(next);
      setOpen(null);
      top.current?.scrollIntoView({ behavior: "smooth" });
      void rehearse(first.scenarios.length, next, guards, false);
    } catch (e) {
      setDraftError((e as Error).message);
    }
    setReading(false);
  };

  const total = first?.scenarios.length ?? 22;
  const finished = outcomes.length === total;
  const status = reading ? "Reading the message." : busy ? `Rehearsing ${outcomes.length} of ${total}. Each one is a real run.` : finished ? `${tally(outcomes)}. ${difference(before, outcomes)}` : "";
  const on = GUARD_ORDER.filter((g) => guards[g]).length;
  const alert = error && (
    <p className="error" role="alert">
      {error} <button disabled={reading} onClick={() => (first && job ? again(guards) : void reset())}>Run again</button>
    </p>
  );

  return (
    <>
      <header>
        <strong>AI workflow crash rehearsal</strong>
        <button disabled={reading} onClick={() => void reset()}>Reset sample data</button>
      </header>
      <main>
        <h1 ref={top}>{headline(outcomes, total)}</h1>
        <p className="lead">
          For engineers who turn an AI prototype into software that can be trusted. A local business asks for a change. The workflow below makes it. This page runs it {total} times, each time with one
          failure at one step: the worker process is killed, an answer is lost, the model invents a value. Then it counts what is left behind. The business and the outside services are invented.
        </p>
        <p className="status" aria-live="polite">
          {status}
        </p>
        {alert}
        <p className="next">
          <b>{on ? "Try this:" : "Start here:"}</b> {on ? "switch one guard off and see which runs break." : <>press a red run to see what happened, then <a href="#guards">turn on the guards</a>.</>}
        </p>

        <div className="board">
          <section aria-label="The workflow">
            <h2>The workflow, one failure at a time</h2>
            {job && (
              <blockquote>
                {job.request}
                <footer>
                  <b>{job.reading.by === "model" ? "Read by the model." : "Read by rule, not by a model."}</b> {job.reading.why} The runs repeat this reading. Changes:{" "}
                  {Object.entries(job.reading.changes).map(([k, v]) => `${k} "${v}"`).join(", ")}
                </footer>
              </blockquote>
            )}
            <p className={`plain ${plain ? (isBad(plain.verdict) ? "bad" : "good") : ""}`}>Without a failure: <b>{plain ? VERDICTS[plain.verdict] : "..."}</b></p>
            <ol>
              {STEPS.map(({ step, title, about }) => (
                <li key={step}>
                  <div className="step"><b>{title}</b><span>{about}</span></div>
                  <div className="cells">
                    {first?.scenarios.map((s, i) => {
                      if (s.step !== step) return null;
                      const o = outcomes[i], was = before?.[i];
                      return (
                        <button key={i} className={`cell ${o?.verdict ?? "wait"}`} aria-expanded={open === i} disabled={!o} onClick={() => setOpen(open === i ? null : i)}>
                          <span>{faultName(s)}</span>
                          <b>{o ? VERDICTS[o.verdict] : "..."}</b>
                          {o && was && was.verdict !== o.verdict && <small>was: {VERDICTS[was.verdict]}</small>}
                        </button>
                      );
                    })}
                  </div>
                  {open !== null && first?.scenarios[open]?.step === step && outcomes[open] && <Run title={`${title}: ${faultName(first.scenarios[open]!).toLowerCase()}`} outcome={outcomes[open]!} busy={busy || deciding} decide={(d) => void decide(open, d)} />}
                </li>
              ))}
            </ol>
          </section>

          <aside id="guards" aria-label="Guards">
            <h2>Guards <span>{on} of {GUARD_ORDER.length} on</span></h2>
            <p>The steps stay the same. Each guard is one piece of engineering that the prototype lacks.</p>
            <div className="both">
              <button className="main" disabled={!job || reading || on === GUARD_ORDER.length} onClick={() => again(allGuards(true))}>Turn on all guards</button>
              <button disabled={!job || reading || on === 0} onClick={() => again(allGuards(false))}>Back to the prototype</button>
            </div>
            <p className="near" aria-hidden="true">{status}</p>
            {GUARD_ORDER.map((g) => (
              <label key={g}>
                <input type="checkbox" checked={guards[g]} disabled={!job || reading} onChange={(e) => again({ ...guards, [g]: e.target.checked })} />
                <span><b>{GUARD_WORDS[g].title}</b>{GUARD_WORDS[g].about}</span>
              </label>
            ))}
          </aside>
        </div>

        {draft && (
          <section className="own">
            <h2>Use your own message</h2>
            <p>Write what a customer would write. It is read {first?.model ? "by the model, or by rule if its answer fails the check" : "by rule, because no model is connected here"}. Then all {total} runs start again. The rules find one phone number, one web address, one line of hours and one offer in quotes.</p>
            <label>Message from the customer
              <textarea rows={4} maxLength={2000} value={draft.request} onChange={(e) => setDraft({ ...draft, request: e.target.value })} />
            </label>
            <div className="fields">
              {(["name", ...FIELDS] as const).map((f) => (
                <label key={f}>{f === "name" ? "Business" : `Record now: ${f}`}
                  <input maxLength={200} value={draft.listing[f]} onChange={(e) => setDraft({ ...draft, listing: { ...draft.listing, [f]: e.target.value } })} />
                </label>
              ))}
            </div>
            {draftError && <p className="error" role="alert">{draftError}</p>}
            <button className="main" disabled={reading || !draft.request.trim()} onClick={() => void own()}>{reading ? "Reading..." : "Read and rehearse"}</button>
          </section>
        )}
      </main>
    </>
  );
}
