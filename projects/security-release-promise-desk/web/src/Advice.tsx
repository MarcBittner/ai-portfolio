import { useEffect, useMemo, useRef, useState } from "react";
import { MOST_CHANGES, neededFor, PAIR_LIMIT, scoreOf, type Allowed } from "./model/advise";
import { applyAll } from "./model/changes";
import { simulate } from "./model/simulate";
import type { Change, Plan, Run } from "./model/types";
import { and, headline, moves, sayChange, sayPrice } from "./model/words";

interface Found { sets: { name: string; changes: Change[] }[]; tried: number; everyPair: boolean }

const CHOICES: [keyof Allowed, string][] = [
  ["swap", "Swap on-call weeks"], ["coach", "Coach a second approver"], ["lend", "Lend people to the other team"], ["stop", "Stop work"],
];

const percent = (text: string) => Math.min(100, Math.max(0, Math.round(Number(text) || 0)));

export function Advice({ asked, plan, run, allowed, floor, onAllowed, onFloor, onUse, onShow }: {
  /** Goes up by one each time the search is asked for from the top of the page. */
  asked: number;
  plan: Plan; run: Run; allowed: Allowed; floor: number;
  onAllowed: (a: Allowed) => void; onFloor: (f: number) => void; onUse: (c: Change[]) => void;
  onShow: (id: string) => void;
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

  const [typed, setTyped] = useState(String(floor));
  useEffect(() => setTyped((t) => (percent(t) === floor ? t : String(floor))), [floor]);

  const box = useRef<HTMLElement>(null);
  const answered = useRef(asked);
  useEffect(() => {
    if (asked === answered.current) return;
    answered.current = asked;
    search();
    box.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  const now = scoreOf(plan, 0, run);
  const late = plan.work.filter((w) => run.fates.get(w.id)!.missed);
  const movable = late.find((w) => !w.fixed && run.fates.get(w.id)!.arrives !== null);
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
          At least <input type="number" min={0} max={100} value={typed} aria-label="Least percent for security and reliability"
            onChange={(e) => { setTyped(e.target.value); onFloor(percent(e.target.value)); }} onBlur={() => setTyped(String(floor))} /> % of days for security and reliability
          <small className={now.belowFloor ? "late" : ""}>Now {now.share.toFixed(1)}%{now.belowFloor ? ", below your floor" : ""}</small>
        </label>
        <button className="main" onClick={search} disabled={state === "busy"}>{state === "busy" ? "Trying changes…" : "Search with these limits"}</button>
      </div>
      {state === "busy" && plan.work.length > 30 && <p>A plan of this size can take half a minute.</p>}
      {state === "failed" && <p className="broke">The search did not start. Check the connection and press the button again.</p>}
      {found && (
        <p aria-live="polite">
          Tried {found.tried.toLocaleString("en-US")} sets of changes, {found.everyPair ? "with each single change and each pair of them" : `with each single change and the pairs of the ${PAIR_LIMIT} best`}. A plan has at most {MOST_CHANGES} changes.
          {cards.length > 0 && " Smallest means the lowest price: a new order or an on-call swap counts 1, coaching or a new owner 2, the same across teams 3, stopped work 3."}
          {!cards.length && (perfect ? " Your promises are already kept, so there is nothing to change."
            : late.length ? " None of them keeps more promises than you keep now."
              : now.belowFloor ? ` None of them reaches the ${floor}% for security and reliability.` : " None of them brings a stopped promise back. Undo the stop at the top of the page.")}
          {!cards.length && late.length > 0 && !movable && " No date can be offered here either. Allow more kinds of change, or change the plan."}
        </p>
      )}
      {found && !cards.length && movable && (
        <p>What is left is a call to {movable.customer}. <button className="main" onClick={() => onShow(movable.id)}>Show the date to offer</button></p>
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
                  {c.needed[i].missed.length > 0 && <span>Without it {and(c.needed[i].missed.map((id) => `${id} for ${plan.work.find((w) => w.id === id)!.customer}`))} {c.needed[i].missed.length === 1 ? "is" : "are"} late.</span>}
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
