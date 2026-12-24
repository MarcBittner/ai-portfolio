"use client";
import { type ReactNode, useEffect, useState } from "react";
import type { NightState } from "@/pipeline/night.ts";
import { Button } from "./ui.tsx";

type Props = {
  state: NightState;
  act: (a: "start" | "reset" | "kill" | "writer-down", restart?: boolean) => Promise<void>;
  open: (child: number | null) => void;
  leave: () => void;
  /** another visitor's run is going */
  locked: boolean;
  error: string | null;
};
type Stop = { title: string; text: ReactNode; target: string; button?: string; run?: () => void | Promise<void>; enter?: () => void };

export function Tour({ state, act, open, leave, locked, error }: Props) {
  const [at, setAt] = useState(0);
  /** Set by step 4: kill the worker once about half of the lessons are ready. */
  const [killAtHalf, setKillAtHalf] = useState(false);
  const settled = state.ledger.ready + state.ledger.reserve + state.ledger.person;
  useEffect(() => {
    if (killAtHalf && state.started && !state.finished && settled >= 15) { setKillAtHalf(false); void act("kill"); }
  }, [killAtHalf, settled, state.started, state.finished, act]);

  /** The two lessons of steps 2 and 3 have nothing to show before a run reached them. */
  const missing = (child: number) => !state.lessons.find((l) => l.child === child)?.problem;
  const first = (child: number): Partial<Stop> => (missing(child) ? { button: "Prepare tomorrow’s lessons first", run: () => act("start") } : {});

  const stops: Stop[] = [
    { title: "Prepare tomorrow’s lessons", target: "counts", button: "Prepare tomorrow’s lessons", run: () => act("start"), enter: () => open(null),
      text: <>The rows fill in, the child who starts first on top. The line above the list counts up. It takes about 20 seconds.</> },
    { title: "Child 07: the voice and the screen disagree", target: "panel", enter: () => open(7), ...first(7),
      text: <>The voice says forty-six, the screen says 6 × 8 = 48. The next card shows the repair of that one line and the second proof of the whole lesson.</> },
    { title: "Child 19: the answer is right, the lesson fails", target: "panel", enter: () => open(19), ...first(19),
      text: <>The step reads “6 × 7 = 42 + 8 = 50”. The answer, 50, is right. But 6 × 7 is not 50, and a child who copies the line learns a wrong use of the equals sign.</> },
    { title: "Kill the worker", target: "clock", button: "Start again, then kill at half", run: async () => { await act("start"); setKillAtHalf(true); }, enter: () => open(null),
      text: <>This sends SIGKILL to the real process. A new worker appears with a new process number and carries on. Finished steps run twice: <strong>{state.ledger.finishedTwice}</strong>. Calls that had to be sent again: <strong>{state.ledger.lostCalls}</strong>.{killAtHalf ? " Waiting for half of the lessons." : ""}</> },
    { title: "The writer goes down", target: "clock", button: "Writer goes down at 4:00", run: () => act("writer-down", true), enter: () => { setKillAtHalf(false); open(null); },
      text: <>The night starts again and every call is refused. After five refusals the run asks only every 20 minutes. Watch the clock pass 6:30: the lessons due at 7:00 change to “reserve lesson”, the others keep trying.</> },
    { title: "Publish without proof", target: "publish", enter: () => open(null),
      text: <>Press “Publish without proof”. Three updates go to the database by hand, and Postgres refuses all three. No application code takes part in that.</> },
    { title: "Check your own lesson", target: "check", enter: () => open(null),
      text: <>Press “Check this lesson”, or paste one of yours. Nothing is stored.</> },
  ];
  const stop = stops[at]!;
  /** Step 1 is over when all lessons are there. */
  const done = at === 0 && state.finished;

  useEffect(() => {
    stops[at]!.enter?.();
    const id = stops[at]!.target;
    const phone = window.matchMedia("(max-width: 1023px)").matches;
    let el: HTMLElement | null = null;
    let tries = 0;
    // The panel appears after the row is opened. On a phone this card covers half of it, so go to the wrong line itself.
    const t = setInterval(() => {
      el = document.getElementById(id === "panel" && phone && tries < 20 ? "mistake" : id);
      if (!el && tries++ < 25) return;
      clearInterval(t);
      el?.scrollIntoView({ block: "start" });
      el?.classList.add("lit");
    }, 80);
    return () => { clearInterval(t); el?.classList.remove("lit"); };
  }, [at]);

  return (
    <aside aria-label="Tour" className={`fixed inset-x-3 bottom-3 z-20 mx-auto max-h-[45vh] max-w-xl overflow-y-auto rounded-lg border border-ink bg-sheet p-4 shadow-xl sm:mx-0 ${stop.target === "panel" ? "sm:right-auto sm:left-4" : "sm:left-auto sm:right-4"}`}>
      <div className="flex items-baseline justify-between gap-3">
        <p className="text-[13px] text-soft">Step {at + 1} of {stops.length}</p>
        <button type="button" onClick={leave} className="min-h-8 px-1 text-[14px] underline">Leave the tour</button>
      </div>
      <h2 className="text-lg font-semibold">{stop.title}</h2>
      <p className="mt-1 text-[15px]">{stop.text}</p>
      {locked ? <p className="mt-2 text-[14px] text-ask">Another visitor started this run. The button below is yours when it ends, in about a minute.</p> : error && <p className="mt-2 text-[14px] text-pen">{error}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {stop.run && <Button look={done ? "plain" : "main"} disabled={locked} onClick={() => void stop.run!()}>{stop.button}</Button>}
        {at > 0 && <Button onClick={() => setAt(at - 1)}>Back</Button>}
        <Button look={stop.run && !done ? "plain" : "main"} onClick={() => (at + 1 < stops.length ? setAt(at + 1) : leave())}>{at + 1 < stops.length ? "Next step" : "End the tour"}</Button>
      </div>
    </aside>
  );
}
