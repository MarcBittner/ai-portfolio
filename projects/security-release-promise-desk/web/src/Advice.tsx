import { useEffect, useMemo, useRef, useState } from "react";
import { neededFor, scoreOf, type Allowed } from "./model/advise";
import { applyAll } from "./model/changes";
import { simulate } from "./model/simulate";
import type { Change, Plan, Run } from "./model/types";
import { and, headline, moves, sayChange, sayPrice } from "./model/words";

interface Found { sets: { name: string; changes: Change[] }[]; tried: number; everyPair: boolean }

const CHOICES: [keyof Allowed, string][] = [
  ["swap", "Swap on-call weeks"], ["coach", "Coach a second approver"], ["lend", "Lend people to the other team"], ["stop", "Stop work"],
];

export function Advice({ asked, plan, run, allowed, floor, onAllowed, onFloor, onUse }: {
  /** Goes up by one each time the search is asked for from the top of the page. */
  asked: number;
  plan: Plan; run: Run; allowed: Allowed; floor: number;
  onAllowed: (a: Allowed) => void; onFloor: (f: number) => void; onUse: (c: Change[]) => void;
}) {
  const [found, setFound] = useState<Found | null>(null);
  const [state, setState] = useState<"idle" | "busy" | "failed">("idle");
  const worker = useRef<Worker | null>(null);

  const stop = () => { worker.current?.terminate(); worker.current = null; };
  // An answer to an older plan must never be shown next to a newer one.
  useEffect(() => { setFound(null); setState("idle"); return stop; }, [plan, allowed]);

  const search = () => {
    stop();
    setFound(null);
    setState("busy");
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    worker.current = w;
    w.onmessage = (e: MessageEvent<Found>) => { setFound(e.data); setState("idle"); stop(); };
    w.onerror = () => { setState("failed"); stop(); };
    w.postMessage({ plan, allowed });
  };

  const box = useRef<HTMLElement>(null);
  const answered = useRef(asked);
  useEffect(() => {
    if (asked === answered.current) return;
    answered.current = asked;
    search();
    box.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  const now = scoreOf(plan, 0, run);
  const perfect = now.missed === 0 && !now.belowFloor;
  const cards = useMemo(() => (found?.sets ?? []).map((s) => {
    const next = applyAll(plan, s.changes);
    const after = simulate(next);
    return { ...s, next, after, needed: neededFor(plan, s.changes), score: scoreOf(next, 0, after), moved: moves(run, next, after) };
  }), [found, plan, run]);

  return (
    <section ref={box}>
      <h2>The smallest change that keeps the most promises</h2>
      <div className="controls">
        <fieldset>
          <legend>You allow</legend>
          {CHOICES.map(([k, label]) => (
            <label key={k}><input type="checkbox" checked={allowed[k]} onChange={(e) => onAllowed({ ...allowed, [k]: e.target.checked })} />{label}</label>
          ))}
        </fieldset>
        <label className="floor">
          At least <input type="number" min={0} max={100} value={floor} aria-label="Least percent for security and reliability"
            onChange={(e) => onFloor(Math.min(100, Math.max(0, Math.round(Number(e.target.value) || 0))))} /> % of days for security and reliability
          <small className={now.belowFloor ? "late" : ""}>Now {now.share.toFixed(1)}%{now.belowFloor ? ", below your floor" : ""}</small>
        </label>
        <button className="main" onClick={search} disabled={state === "busy"}>{state === "busy" ? "Trying changes…" : "Search with these limits"}</button>
      </div>
      {state === "failed" && <p className="broke">The search stopped with an error. Press the button to run it again.</p>}
      {found && (
        <p aria-live="polite">
          Tried {found.tried.toLocaleString("en-US")} sets of changes, {found.everyPair ? "every single change and every pair included" : "every single change and the pairs of the 120 best included"}.
          {!cards.length && (perfect ? " Every promise is already kept, so there is nothing to change." : " None of them keeps more promises than you keep now. What is left is a call: press the late row above for the date to offer.")}
        </p>
      )}
      <div className="cards">
        {cards.map((c) => (
          <article key={c.name}>
            <h3>{c.name}</h3>
            <p className={c.score.missed ? "result" : "result ok"}>{headline(c.next, c.after).text}{c.score.belowFloor && ` Only ${c.score.share.toFixed(1)}% goes to security and reliability.`}</p>
            <ol>
              {c.changes.map((x, i) => (
                <li key={i}>
                  <b>{sayChange(x, plan)}</b>
                  <span>{sayPrice(x, plan)}</span>
                  {c.needed[i].missed.length > 0 && <span>Without it {and(c.needed[i].missed)} {c.needed[i].missed.length === 1 ? "is" : "are"} late.</span>}
                  {c.needed[i].belowFloor && <span>Without it the {floor}% floor is not held.</span>}
                </li>
              ))}
            </ol>
            <details>
              <summary>{c.moved.later.length} arrive later, {c.moved.sooner.length} sooner</summary>
              {c.moved.later.length > 0 && <p>Later: {c.moved.later.join("; ")}.</p>}
              {c.moved.sooner.length > 0 && <p>Sooner: {c.moved.sooner.join("; ")}.</p>}
            </details>
            <button className="main" onClick={() => onUse(c.changes)}>Use this plan</button>
          </article>
        ))}
      </div>
    </section>
  );
}
