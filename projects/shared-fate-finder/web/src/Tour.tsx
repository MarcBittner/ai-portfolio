import { useEffect } from "react";
import type { Tab } from "./App";
import type { State } from "./types";

export type Target = { tab?: Tab; top?: boolean };

const STEPS: { title: string; text: (s: State, limited: boolean) => string; target: Target; press: string; done: (s: State) => boolean }[] = [
  {
    title: "Break claims", target: { top: true }, press: "claims",
    text: (s) => s.layout === "slices"
      ? "The service is cut already. Press Reset sample data, then Break claims."
      : "Press Break claims. The insurer gets slow, and the Claims row turns red for Booking and Sign-in too. The card next to the grid names the line that did it.",
    done: (s) => s.layout === "one" && !!s.grids.one.claims,
  },
  {
    title: "Break notes", target: { top: true }, press: "notes",
    text: () => "Press Notes in the grid. Some parts die and others live. Then open “Why these and not those?”: plain def routes wait for a thread, async def routes do not.",
    done: (s) => !!s.grids.one.notes,
  },
  {
    title: "Cut into slices", target: { tab: "plan" }, press: "cut",
    text: () => "Four processes, three plans, and the reason for the first. Press Cut into slices. The big number is how many requests failed during the move.",
    done: (s) => s.layout === "slices",
  },
  {
    title: "Break claims again", target: { top: true }, press: "claims",
    text: () => "Press Break claims again. The same fault, the same number of processes. Now only Claims suffers.",
    done: (s) => !!s.grids.slices.claims,
  },
  {
    title: "Run the migration", target: { tab: "stays" }, press: "migration",
    text: (s, limited) => !s.migrations.without
      ? "Press Run the migration. Everything that uses the appointments table stops, cut or not."
      : limited ? "Now press Run the migration again. It gives up, the queue clears, and it gets through later." : "Now press Give the migration a time limit, and run it again.",
    done: (s) => !!s.migrations.without && !!s.migrations.with,
  },
  {
    title: "What the cut costs", target: { tab: "cost" }, press: "rush",
    text: () => "Press Measure the rush in both layouts. A slice has fewer connections to borrow, so its slowest requests can take longer. Read the numbers before and after.",
    done: (s) => !!s.costs.one && !!s.costs.slices,
  },
  {
    title: "Check your own code", target: { tab: "own" }, press: "read",
    text: () => "The box holds a short example with two faulty lines. Press Read this code, or send a file of your own.",
    done: () => false,
  },
];

export function Tour({ step, state, limited, go, onStep }: {
  step: number; state: State; limited: boolean; go: (t: Target) => void; onStep: (n: number | null) => void;
}) {
  const now = STEPS[step];
  useEffect(() => {
    go(STEPS[step].target);
    if (window.innerWidth > 600 || !STEPS[step].press) return;
    // On a phone the button of this step can be far from where the tab begins.
    const timer = window.setTimeout(() => document.querySelector(`[data-tour="${STEPS[step].press}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 600);
    return () => window.clearTimeout(timer);
  }, [step, go]);
  useEffect(() => {
    const want = step === 4 && state.migrations.without && !limited ? "limit" : now.press;
    const button = want ? document.querySelector(`[data-tour="${want}"]`) : null;
    button?.classList.add("pointed");
    return () => button?.classList.remove("pointed");
  });
  const done = now.done(state) && !state.task;
  return (
    <aside className="tour" aria-label="Tour">
      <small>Step {step + 1} of {STEPS.length}{done && " · done"}</small>
      <h3>{now.title}</h3>
      <p>{now.text(state, limited)}</p>
      <div className="actions">
        {step > 0 && <button onClick={() => onStep(step - 1)}>Back</button>}
        {step < STEPS.length - 1 && <button className={done ? "primary" : ""} onClick={() => onStep(step + 1)}>Next</button>}
        <button className="quietbutton" onClick={() => onStep(null)}>{step === STEPS.length - 1 ? "Finish" : "Leave the tour"}</button>
      </div>
    </aside>
  );
}
