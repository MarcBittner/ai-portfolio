import { useState } from "react";
import type { Searched, State } from "./App";
import { EXACT_LIMIT, type Outcome, type Plan, type Remedy, hoursAnswer } from "./engine";
import { count, names, note, remedyCost, remedyTitle } from "./words";

export function Ways({ state, out, found, busy, onTake, onRate }: { state: State; out: Outcome; found: Searched | null; busy: boolean; onTake: (r: Remedy) => void; onRate: (rate: number) => void }) {
  const { plan, rate } = state;
  if (!out.belowFirms.length) return null;
  const hours = !found?.ways || found.ways.some((r) => r.kind === "hours") ? "" : {
    useless: "Extra hours do not help here.",
    untried: `Extra hours were not worked out: more than ${EXACT_LIMIT} firms could still make it, which is too many to try.`,
    short: "Extra help of up to 40 hours a week in each skill is not enough to save every firm that still has time.",
  }[hoursAnswer(plan, state.order)];
  return (
    <section className="panel">
      <h2>What would change this</h2>
      {!found ? <p className="soft">Press <b>Find the best order</b> first. A new order needs no extra hours, so it comes before asking for more.</p>
        : !found.ways ? <p className="soft">Working out what else could help...</p>
        : !found.ways.length ? <p>No closing condition and no freeze a week later brings the files below the floor down. {hours} If nothing else changes, somebody has to accept the risk.</p>
          : (
            <>
              <p className="soft">Each line is the whole plan worked out again, with its own best order.</p>
              <ul className="ways">
                {found.ways.map((r) => (
                  <li key={r.id}>
                    <div>
                      <b>{remedyTitle(plan, r)}</b>
                      <small>{remedyCost(plan, r, Number.isFinite(rate) ? rate : 0)}</small>
                      <small>Files below the floor: {count(out.belowFiles)} now, <b>{count(r.outcome.belowFiles)}</b> then{r.outcome.belowFirms.length ? ` (${names(r.plan, r.outcome.belowFirms)})` : ""}. Late connections: {out.latePromises.length} now, {r.outcome.latePromises.length} then.</small>
                    </div>
                    <button disabled={busy} onClick={() => onTake(r)}>Use this</button>
                  </li>
                ))}
              </ul>
              {hours && <p className="soft">{hours}</p>}
              {found.ways.some((r) => r.kind === "hours") && <label>Outside help, $ an hour <input type="number" min={0} max={2000} value={Number.isFinite(rate) ? rate : ""} onChange={(e) => onRate(Math.min(2000, Math.max(0, e.target.valueAsNumber)))} /></label>}
            </>
          )}
    </section>
  );
}

export function Note({ plan, out, rate }: { plan: Plan; out: Outcome; rate: number }) {
  const text = note(plan, out, Number.isFinite(rate) ? rate : 0);
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow it. Select the text and copy it."); }
  };
  return (
    <section className="panel">
      <div className="row between"><h2>Note for your manager</h2><button onClick={copy}>Copy the note</button></div>
      <p className="soft" role="status">{said || "Written from the plan above. It follows each change you make."}</p>
      <pre>{text}</pre>
    </section>
  );
}
