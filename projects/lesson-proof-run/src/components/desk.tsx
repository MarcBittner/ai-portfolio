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

export function Desk({ initial, model }: { initial: NightState | null; model: ModelChoices }) {
  const [state, setState] = useState(initial);
  const [open, setOpen] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [tour, setTour] = useState(false);
  const live = useRef(true);

  const refresh = useCallback(async () => {
    try {
      const s = await call<NightState | null>("/api/state");
      if (s && live.current) setState(s);
      setOffline(false);
      return s;
    } catch { setOffline(true); return null; }
  }, []);
  const running = !!state?.started && !state.finished;
  useEffect(() => {
    live.current = true;
    const t = setInterval(refresh, running ? 600 : 2500);
    return () => { live.current = false; clearInterval(t); };
  }, [refresh, running]);

  const act = useCallback(async (action: "start" | "reset" | "kill" | "writer-down", restart = false) => {
    setBusy(true);
    setError(null);
    try { await call("/api/night", { action, restart }); if (action === "reset") setOpen(null); }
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
            <Button id="start" look="main" disabled={busy} onClick={() => act("start")}>{state.started ? "Start again" : "Prepare tomorrow’s lessons"}</Button>
            <Button onClick={() => setTour(true)} disabled={tour}>3-minute tour</Button>
            <Button id="kill" look="pen" disabled={busy} onClick={() => act("kill")}>Kill the worker</Button>
            <Button id="down" look="pen" disabled={busy || (state.writer.down && running)} onClick={() => act("writer-down")}>Writer goes down</Button>
            <Button disabled={busy} onClick={() => act("reset")}>Reset sample data</Button>
          </div>
          <p className="mt-2 text-[14px] text-soft">All visitors share this run, so someone else may start it again.</p>
          <Fail text={offline ? "The server does not answer. This page tries again by itself." : error} />
        </div>
        <Clock state={state} />
      </div>

      <div id="counts" className="mt-6 rounded-md border border-line bg-sheet px-4 py-3">
        <p className="text-[17px]">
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
      {tour && <Tour state={state} act={act} open={setOpen} leave={() => setTour(false)} />}
    </main>
  );
}
