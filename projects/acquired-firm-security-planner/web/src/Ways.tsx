import { useState } from "react";
import type { Searched, State } from "./App";
import type { Outcome, Plan, Remedy } from "./engine";
import { count, names, note, remedyCost, remedyTitle } from "./words";

export function Ways({ state, out, found, busy, onTake, onRate }: { state: State; out: Outcome; found: Searched | null; busy: boolean; onTake: (r: Remedy) => void; onRate: (rate: number) => void }) {
  const { plan, rate } = state;
  if (!out.belowFirms.length) return null;
  return (
    <section className="panel">
      <h2>What would change this</h2>
      {!found ? <p className="soft">Press <b>Find the best order</b> first. Moving hours between firms costs nothing, so it comes before asking for more.</p>
        : !found.ways.length ? <p>Nothing the page can try brings the files below the floor down: no more hours (up to 40 a week in each skill), no freeze a week later, no closing condition. The risk has to be accepted, or the firm works without its new accounts until the season ends.</p>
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
              {found.ways.some((r) => r.kind === "hours") && <label>Outside help, $ an hour <input type="number" min={0} max={2000} value={Number.isFinite(rate) ? rate : ""} onChange={(e) => onRate(Math.min(2000, Math.max(0, e.target.valueAsNumber)))} /></label>}
            </>
          )}
    </section>
  );
}

export function Note({ plan, out }: { plan: Plan; out: Outcome }) {
  const text = note(plan, out);
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow it. Select the text and copy it."); }
  };
  return (
    <section className="panel">
      <div className="row between"><h2>Note for your manager</h2><button onClick={copy}>Copy the note</button></div>
      <p className="soft" role="status">{said || "Written from the plan above. It names the risk somebody has to accept."}</p>
      <pre>{text}</pre>
    </section>
  );
}
