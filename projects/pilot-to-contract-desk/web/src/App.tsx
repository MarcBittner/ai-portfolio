import { useCallback, useEffect, useRef, useState } from "react";
import { getAnswer, getSample, Refused } from "./api.ts";
import { ClausePanel } from "./ClausePanel.tsx";
import { DataPage } from "./DataPage.tsx";
import { Mix } from "./Mix.tsx";
import { Compare, Demands, More, PlanTable } from "./Plan.tsx";
import type { Answer, Desk, Sample } from "./types.ts";
import { facts, verdict } from "./words.ts";

const KEPT = "pilot-to-contract-desk-2";
const opening = ({ columns: _, ...s }: Sample): Desk => ({ ...s, promise: s.bar, forced: [], plan: null, stage: "draft", own: false });

function kept(): Desk | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEPT) ?? "null");
  } catch {
    return null;
  }
}

function keep(d: Desk) {
  try {
    sessionStorage.setItem(KEPT, JSON.stringify(d));
  } catch {
    // A full or blocked store only costs the reader the state after a reload.
  }
}

function useRoute() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const on = () => { setHash(location.hash); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash === "#data" ? "data" : "proposal";
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [a, setAnswer] = useState<Answer | null>(null);
  const [draft, setDraft] = useState<Desk | null>(null);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState("");
  /** What the reader has just set, shown at once while the server works it out. */
  const [asked, setAsked] = useState<Desk | null>(null);
  const [writing, setWriting] = useState(false);
  const turn = useRef(0);
  const route = useRoute();

  const show = useCallback((d: Desk, answer: Answer) => {
    setDesk(d);
    setAnswer(answer);
    keep(d);
  }, []);

  /** Only the last request may change the page, so a slow answer cannot undo a newer one. */
  const go = useCallback(async (work: () => Promise<[Desk, Answer]>) => {
    const mine = ++turn.current;
    setBusy(true);
    setWrong("");
    try {
      const [d, answer] = await work();
      if (mine === turn.current) show(d, answer);
    } catch (e) {
      if (mine === turn.current) setWrong(e instanceof Refused ? e.message : "That did not work. Try again.");
    } finally {
      if (mine === turn.current) {
        setBusy(false);
        setAsked(null);
      }
    }
  }, [show]);

  const open = useCallback(() => {
    void go(async () => {
      const s = await getSample();
      setSample(s);
      const old = kept();
      if (old) {
        try {
          return [old, await getAnswer(old)];
        } catch {
          // What was kept no longer fits this version, so the sample opens instead.
        }
      }
      const d = opening(s);
      return [d, await getAnswer(d)];
    });
  }, [go]);
  useEffect(open, [open]);

  if (!sample || !desk || !a) {
    return (
      <main className="wait">
        <h1>Pilot to contract desk</h1>
        {wrong ? <><p className="bad">{wrong}</p><button className="main" onClick={open}>Try again</button></> : <p className="lead">Reading the pilot...</p>}
      </main>
    );
  }

  const change = (part: Partial<Desk>) => {
    const d = { ...desk, ...part };
    setAsked(d);
    void go(async () => [d, await getAnswer(d)]);
  };
  const reset = () => {
    setDraft(null);
    setWriting(false);
    location.hash = "#proposal";
    const d = opening(sample);
    void go(async () => [d, await getAnswer(d)]);
    window.scrollTo(0, 0);
  };
  const v = verdict(desk, a);
  const f = facts(desk, a);
  const planned = desk.stage === "plan";
  const searched = planned && (desk.plan !== null || desk.forced.length > 0 || desk.bar !== desk.promise);

  return (
    <>
      <header className="top">
        <a className="mark" href="#proposal">Pilot to contract desk</a>
        <nav>
          <a href="#proposal" aria-current={route === "proposal" ? "page" : undefined}>This proposal</a>
          <a href="#data" aria-current={route === "data" ? "page" : undefined}>Your pilot</a>
          <button className="plain" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {route === "data" ? (
        <DataPage draft={draft ?? { ...desk, bar: desk.promise }} sample={sample} onDraft={setDraft} onUse={(d, answer) => {
          turn.current++;
          setBusy(false);
          setDraft(null);
          setWriting(false);
          show(d, answer);
          location.hash = "#proposal";
        }} />
      ) : (
        <main aria-busy={busy}>
          <section className="brief">
            <p className="who">
              <b>What an AI pilot lets you promise in the contract, for the consultant who signs it off.</b> Proposal for {desk.client}.
              {desk.own ? " Your data." : " Sample data, all invented."}
            </p>
            <h1>{v.title} {v.bad && <span className="bad">{v.bad}</span>}</h1>
            <p className="lead">{v.text}</p>
            <div className="actions">
              {!planned && <button className="main" disabled={busy} onClick={() => change({ stage: "plan" })}>{busy ? "Working..." : "Find what we can sign"}</button>}
              {!planned && <span className="hint">It picks a design for each kind of case on one half of the pilot and checks it on the other.</span>}
              {planned && f && !writing && <button className="main" disabled={busy} onClick={() => { setWriting(true); setTimeout(() => document.getElementById("clause")?.scrollIntoView({ behavior: "smooth" }), 60); }}>Write the clause</button>}
              {searched && <button disabled={busy} onClick={() => change({ bar: desk.promise, forced: [], plan: null })}>Undo my changes</button>}
              {planned && <button disabled={busy} onClick={() => { setWriting(false); change({ stage: "draft", bar: desk.promise, plan: null, forced: [] }); }}>Back to the draft</button>}
            </div>
            <div role="status">{wrong && <p className="bad">{wrong}</p>}</div>
          </section>
          {planned && <Demands d={asked ?? desk} a={a} busy={busy} onChange={change} />}
          {planned && a.plan && <PlanTable a={a} asked={asked?.plan ?? null} busy={busy} onPlan={(plan) => change({ plan, forced: [] })} />}
          {planned && a.plan && <Compare d={desk} a={a} />}
          {planned && <More d={desk} a={a} />}
          {planned && writing && f && <ClausePanel f={f} />}
          <Mix a={a} />
          <footer>
            <h2>How a promise is worked out</h2>
            <p>
              Each kind of case is counted apart and weighed by the client's volumes. Half of the pilot chooses the design and the hand-over level that save
              the client most and still clear the bar. The other half measures them. You can sign the rate that holds in 9 of 10 worlds these counts still
              allow. Each rate gets one extra right and one extra wrong case, so a handful of cases cannot look perfect.
              The two numbers you sign are worked out one at a time, so both hold together in a little fewer worlds. A month with few cases swings more than this shows.
            </p>
          </footer>
        </main>
      )}
    </>
  );
}
