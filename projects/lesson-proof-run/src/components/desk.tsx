"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { LessonView, NightState } from "@/pipeline/night.ts";
import { LessonPanel } from "./lesson-panel.tsx";
import { CheckOwn, EvalSection, type ModelChoices, PublishSection, RunFacts } from "./sections.tsx";
import { Tour } from "./tour.tsx";
import { Button, Fail, StateChip, call, childName, n } from "./ui.tsx";

const clockText = (ms: number) => new Date(ms).toLocaleTimeString("en-GB", { timeZone: "America/New_York", hour: "numeric", minute: "2-digit" }).replace(/^0/, "");
const ZONES: Record<string, string> = { "America/New_York": "New York", "America/Chicago": "Chicago", "America/Denver": "Denver", "America/Los_Angeles": "Los Angeles" };

function Clock({ state }: { state: NightState }) {
  const [now, setNow] = useState(state.clockMs);
  useEffect(() => {
    if (!state.started || state.finished) { setNow(state.clockMs); return; }
    const from = performance.now();
    const tick = () => setNow(state.clockMs + (performance.now() - from) * state.rate);
    tick();
    const t = setInterval(tick, 200);
    return () => clearInterval(t);
  }, [state]);
  const worker = state.workers[0];
  const before = state.workers[1];
  return (
    <div id="clock" className="rounded-md border border-line bg-sheet px-4 py-3">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <span className="font-mono text-3xl font-semibold tabular-nums">{clockText(now)}</span>
        <span className="text-[14px] text-soft">New York time · 1 second = 5 minutes</span>
      </div>
      <p className="mt-1 text-[14px]" aria-live="polite">
        {worker && !worker.how ? <>Worker process {worker.pid} is running.</> : <span className="text-pen">No worker is running. A new one starts in a moment.</span>}
        {before?.how === "SIGKILL" || worker?.how === "SIGKILL" ? <> <span className="text-pen">Process {(worker?.how ? worker : before)!.pid} was killed.</span></> : null}
      </p>
      {state.writer.down && <p className="text-[14px] text-pen">The writer is down. {state.writer.paused && !state.finished ? `${n(state.ledger.refused)} refusals. The run asks again at ${state.writer.askAgainAt}.` : `${n(state.ledger.refused)} refusals.`}</p>}
    </div>
  );
}

function Row({ l, open, onOpen }: { l: LessonView; open: boolean; onOpen: () => void }) {
  const elsewhere = l.startsOnClock !== l.start;
  return (
    <li id={`row-${l.child}`}>
      <button type="button" onClick={onOpen} aria-pressed={open} className={`grid w-full grid-cols-[3.75rem_minmax(0,1fr)] gap-x-3 px-3 py-3 text-left transition-colors hover:bg-white sm:grid-cols-[6.5rem_minmax(0,1fr)_auto] ${open ? "bg-blue-bg" : ""}`}>
        <span className="tabular-nums">
          <span className="block font-semibold">{l.start}</span>
          <span className="block text-[12px] leading-tight text-soft">{ZONES[l.zone]}{elsewhere ? `, ${l.startsOnClock} on the clock` : ""}</span>
        </span>
        <span className="min-w-0">
          <span className="block break-words"><strong className="font-semibold">{childName(l.child)}</strong> · grade {l.grade} · {l.skill} · {l.theme}</span>
          {l.problem && <span className={`block break-words text-[14px] ${l.problem.verdict === "wrong" ? "text-pen" : "text-ask"}`}>{l.state === "ready" && <span className="text-tick">Found and repaired: </span>}{l.problem.reason}</span>}
          {l.state === "reserve" && !l.problem && l.note && <span className="block text-[14px] text-soft">{l.note}.</span>}
        </span>
        <span className="col-start-2 mt-1.5 sm:col-start-3 sm:mt-0"><StateChip state={l.state} /></span>
      </button>
    </li>
  );
}

/** The answer to the question in the title, counted from the lessons of this run. */
function Answer({ state }: { state: NightState }) {
  if (!state.started) return <>Press “Prepare tomorrow’s lessons” to find out.</>;
  const wrong = state.lessons.filter((l) => l.problem?.verdict === "wrong");
  const mended = wrong.filter((l) => l.state === "ready").length;
  const { reserve, person } = state.ledger;
  if (!wrong.length && !person && reserve) return <><strong>{reserve} of 40 children</strong> get a reserve lesson, because no draft was ready 30 minutes before they start.</>;
  return (
    <>
      <strong>{wrong.length} of 40 lessons</strong> had a wrong line{wrong.length ? `, ${mended} of them repaired and proved again` : state.finished ? "" : " so far"}.
      {person > 0 && ` ${person === 1 ? "1 needs a person" : `${person} need a person`}, and until then ${person === 1 ? "that child has" : "those children have"} a reserve lesson.`}
      {reserve > 0 && ` ${reserve === 1 ? "1 child gets" : `${reserve} children get`} a reserve lesson instead of a draft.`}
    </>
  );
}

/** Names this tab until it is closed, so that a reload keeps the run. It says nothing about the visitor. */
function visitorWord() {
  try { return (window.sessionStorage.visitor ||= Math.random().toString(36).slice(2)); } catch { return Math.random().toString(36).slice(2); }
}

export function Desk({ initial, model }: { initial: NightState | null; model: ModelChoices }) {
  const [state, setState] = useState(initial);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [tour, setTour] = useState(false);
  const live = useRef(true);
  const visitor = useRef("");
  const opened = useRef<number | null>(null);

  const refresh = useCallback(async () => {
    try {
      visitor.current ||= visitorWord();
      const s = await call<NightState | null>(`/api/state?visitor=${visitor.current}`);
      if (s && live.current) setState(s);
      setOffline(false);
      return s;
    } catch { setOffline(true); return null; }
  }, []);
  const running = !!state?.started && !state.finished;
  const locked = running && state?.by === "another";
  useEffect(() => { void refresh(); }, [refresh]);
  /** On a phone the lesson takes the place of the list, so the page has to follow. */
  useEffect(() => {
    const before = opened.current;
    opened.current = open;
    if (tour || open === before || !window.matchMedia("(max-width: 1023px)").matches) return;
    document.getElementById(open === null ? `row-${before}` : "panel")?.scrollIntoView({ block: open === null ? "center" : "start", behavior: "instant" });
  }, [open, tour]);
  useEffect(() => {
    live.current = true;
    const t = setInterval(refresh, running ? 600 : 2500);
    return () => { live.current = false; clearInterval(t); };
  }, [refresh, running]);

  const act = useCallback(async (action: "start" | "reset" | "kill" | "writer-down", restart = false) => {
    setBusy(true);
    setError(null);
    try { await call("/api/night", { action, restart, visitor: (visitor.current ||= visitorWord()) }); if (action === "reset") setOpen(null); }
    catch (e) { setError((e as Error).message); }
    finally { live.current = true; await refresh(); setBusy(false); }
  }, [refresh]);

  if (!state) return <main className="p-6"><p>The sample data is being prepared. Load the page again in a moment.</p></main>;
  const c = state.counts;
  const view = state.lessons.find((l) => l.child === open) ?? null;
  const settled = state.ledger.ready + state.ledger.reserve + state.ledger.person;

  return (
    <main className={`mx-auto max-w-6xl px-4 pt-8 sm:px-6 ${tour ? "pb-96" : "pb-16"}`}>
      <header>
        <h1 className="max-w-[22ch] text-3xl font-semibold sm:max-w-none sm:text-4xl">Tomorrow’s 40 lessons. Which ones would teach something wrong?</h1>
        <p className="mt-3 max-w-[70ch] text-lg">Each lesson was written for one child last night. Code works out every number again before the child sees it.</p>
        <p className="mt-2 max-w-[75ch] text-[15px] text-soft">
          <strong className="font-semibold text-ink">Stored drafts.</strong> The lessons are files, and mistakes were planted in 11 of them. The proof, the run, the kill and the refusals are real. Children are numbers on purpose: the writer never gets a name.
        </p>
      </header>

      <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_24rem] lg:items-start">
        <div>
          <div className="flex flex-wrap gap-2">
            <Button id="start" look="main" disabled={busy || locked} onClick={() => act("start")}>{state.started ? "Start again" : "Prepare tomorrow’s lessons"}</Button>
            <Button onClick={() => setTour(true)} disabled={tour}>3-minute tour</Button>
            <Button id="kill" look="pen" disabled={busy || locked} onClick={() => act("kill")}>Kill the worker</Button>
            <Button id="down" look="pen" disabled={busy || locked || (state.writer.down && running)} onClick={() => act("writer-down")}>Writer goes down</Button>
            <Button disabled={busy || locked} onClick={() => act("reset")}>Reset sample data</Button>
          </div>
          <p className="mt-2 text-[14px] text-soft" aria-live="polite">{locked ? <strong className="font-medium text-ask">Another visitor started this run. The buttons are yours when it ends, in about a minute.</strong> : "All visitors share one run. Who starts it keeps the buttons until it ends."}</p>
          <Fail text={offline ? "The server does not answer. This page tries again by itself." : error} />
        </div>
        <Clock state={state} />
      </div>

      <div id="counts" className="mt-6 rounded-md border border-line bg-sheet px-4 py-3">
        <p className="text-lg"><Answer state={state} /></p>
        <p className="mt-1">
          <strong className="tabular-nums">{n(c.worked)}</strong> lines worked out · <strong className="tabular-nums text-pen">{n(c.wrong)}</strong> wrong · <strong className="tabular-nums text-ask">{n(c.notChecked)}</strong> nobody could check · <strong className="tabular-nums">{state.ledger.callsPerReady ? state.ledger.callsPerReady.toFixed(2) : "0"}</strong> writer calls per ready lesson
        </p>
        <p className="text-[14px] text-soft">{state.started ? `${settled} of 40 children have a proved lesson waiting. Second proofs are counted as well.` : "Nothing has run yet."} <span>Finished steps run twice: <strong className="text-ink">{state.ledger.finishedTwice}</strong></span></p>
      </div>

      <div className="mt-4 grid gap-6 lg:grid-cols-2 lg:items-start">
        <ol className={`min-w-0 divide-y divide-line rounded-md border border-line bg-sheet ${view ? "max-lg:hidden" : "lg:col-span-2"}`} aria-label="Lessons, the child who starts first on top">
          {state.lessons.map((l) => <Row key={l.id} l={l} open={open === l.child} onOpen={() => setOpen(open === l.child ? null : l.child)} />)}
        </ol>
        {view && <div id="panel" className="min-w-0 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto lg:pr-1"><LessonPanel view={view} onClose={() => setOpen(null)} /></div>}
      </div>

      <div className="mt-12 grid gap-12">
        <RunFacts state={state} />
        <PublishSection />
        <CheckOwn model={model} />
        <EvalSection />
      </div>
      {tour && <Tour state={state} locked={locked} error={error} act={act} open={setOpen} leave={() => setTour(false)} />}
    </main>
  );
}
