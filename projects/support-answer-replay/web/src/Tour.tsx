import { useState } from "react";

export interface TourStep { button: string; before: string; after: string; run: () => Promise<unknown> }

/** Presses the same buttons a visitor would, on the live data. It holds no results of its own. */
export function Tour({ steps, fresh, busy, act, reset, leave }: {
  steps: TourStep[]; fresh: boolean; busy: boolean; act: (work: () => Promise<unknown>) => Promise<boolean>;
  reset: () => Promise<unknown>; leave: () => void;
}) {
  const [at, setAt] = useState(0);
  const [done, setDone] = useState(false);
  const step = steps[at];
  const last = at === steps.length - 1;
  const usedUp = at === 0 && !done && !fresh;
  return (
    <aside className="tour" aria-label="Tour">
      <p className="muted">Tour, step {at + 1} of {steps.length}</p>
      {usedUp ? (
        <>
          <p>The sample data is already past the start of this tour.</p>
          <button disabled={busy} onClick={() => act(reset)}>Reset sample data</button>{" "}
        </>
      ) : (
        <>
          <p aria-live="polite">{done ? step.after : step.before}</p>
          {!done && <button disabled={busy} onClick={async () => { if (await act(step.run)) setDone(true); }}>{step.button}</button>}
          {done && !last && <button disabled={busy} onClick={() => { setAt(at + 1); setDone(false); }}>Next</button>}{" "}
        </>
      )}
      <button className="quiet" onClick={leave}>{last && done ? "Finish" : "Leave the tour"}</button>
    </aside>
  );
}
