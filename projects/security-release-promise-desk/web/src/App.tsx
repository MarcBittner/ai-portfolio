import { useEffect, useMemo, useRef, useState } from "react";
import { Advice } from "./Advice";
import { Board } from "./Board";
import { Detail } from "./Detail";
import { Events } from "./Events";
import { NoteView } from "./NoteView";
import { OwnPlan } from "./OwnPlan";
import { People } from "./People";
import type { Allowed } from "./model/advise";
import { long, short } from "./model/calendar";
import { applyChange, onCallGaps } from "./model/changes";
import { readPlan, type Texts } from "./model/intake";
import { SAMPLE } from "./model/sample";
import { restore, type Saved } from "./model/saved";
import { simulate } from "./model/simulate";
import type { Change, Plan } from "./model/types";
import { and, bottleneck, days, headline, held, sayChange, sayStatus, stuck } from "./model/words";

const KEY = "release-promises";
const ALLOWED: Allowed = { lend: true, swap: true, stop: true, coach: true };

function planOf(texts: Texts): Plan {
  const r = readPlan(texts);
  if ("errors" in r) throw new Error(r.errors.join("\n"));
  return r.plan;
}
const fresh = (texts: Texts): Saved => ({ texts, changes: [], allowed: ALLOWED, floor: planOf(texts).rules.floor });

function start(): Saved {
  try {
    return restore(localStorage.getItem(KEY)) ?? fresh(SAMPLE);
  } catch {
    return fresh(SAMPLE);
  }
}

type View = "desk" | "own" | "note";
/** The view is in the address, so the back button of the browser goes back to the promises. */
const viewNow = (): View => (location.hash === "#own" ? "own" : location.hash === "#note" ? "note" : "desk");

/** Promises first, dates that cannot move on top, then by date. The order does not follow the changes made. */
function order(plan: Plan): string[] {
  const promised = plan.work.filter((w) => w.due).sort((a, b) => Number(b.fixed) - Number(a.fixed) || a.due.localeCompare(b.due));
  return [...promised, ...plan.work.filter((w) => !w.due)].map((w) => w.id);
}

export function App() {
  const [state, setState] = useState<Saved>(start);
  const [view, show] = useState<View>(viewNow);
  useEffect(() => {
    const follow = () => show(viewNow());
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);
  const setView = (v: View) => {
    if (v !== viewNow()) history.pushState(null, "", v === "desk" ? location.pathname : `#${v}`);
    show(v);
    window.scrollTo(0, 0);
  };
  const [picked, setPicked] = useState<string | null>(null);
  const [asked, setAsked] = useState(0);
  const { texts, changes, allowed, floor } = state;

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* A browser that keeps nothing still works. */ }
  }, [state]);

  const base = useMemo(() => {
    const p = planOf(texts);
    return { ...p, rules: { ...p.rules, floor } };
  }, [texts, floor]);
  const steps = useMemo(() => {
    const list: { change: Change; fits: boolean; plan: Plan }[] = [];
    let at = base;
    for (const change of changes) {
      const next = applyChange(at, change);
      at = next ?? at;
      list.push({ change, fits: next !== null, plan: at });
    }
    return list;
  }, [base, changes]);
  const plan = steps.at(-1)?.plan ?? base;
  const run = useMemo(() => simulate(plan), [plan]);
  const rows = useMemo(() => order(base), [base]);

  const lastAdd = useRef(0);
  const add = (...more: Change[]) => {
    // A double click must not log an outage twice or press the button that moved into its place.
    if (Date.now() - lastAdd.current < 600) return;
    lastAdd.current = Date.now();
    setState((s) => ({ ...s, changes: [...s.changes, ...more] }));
  };
  const pick = (id: string) => {
    setPicked(id);
    // On a narrow screen the panel is below the list, so a press would seem to do nothing.
    if (window.matchMedia("(max-width: 1100px)").matches) {
      requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" }));
    }
  };
  const undo = (i: number) => setState((s) => ({ ...s, changes: s.changes.filter((_, n) => n !== i) }));
  const reset = () => { setState(fresh(SAMPLE)); setPicked(null); setView("desk"); };

  const top = headline(plan, run);
  const neck = bottleneck(plan, run);
  const holds = held(plan, run);
  const firstLate = rows.find((id) => run.fates.get(id)?.missed);
  const shown = picked && run.fates.has(picked) ? picked : firstLate ?? rows.find((id) => run.fates.has(id)) ?? null;

  const who = (id: string) => plan.work.find((w) => w.id === id)!.customer;
  const lastPlan = steps.length > 1 ? steps[steps.length - 2].plan : base;
  const last = steps.at(-1);
  const broke = useMemo(() => {
    if (!last?.fits) return [];
    const was = simulate(lastPlan);
    return plan.work.filter((w) => run.fates.get(w.id)!.missed && was.fates.get(w.id)?.missed === false);
  }, [last, lastPlan, plan, run]);
  const news = last && (last.change.type === "outage" || last.change.type === "out");
  const noWay = stuck(plan);
  const gaps = onCallGaps(plan);

  return (
    <>
      <header>
        <div>
          <h1>Release promise desk</h1>
          <p>For the manager of several engineering teams: which customer dates will slip, who they wait for, and the smallest change that saves them.</p>
          <p className="today">{long(plan.rules.today)}. {plan.people.length} engineers, {and([...new Set(plan.people.map((p) => p.team))])}.</p>
        </div>
        <nav>
          {view !== "desk" && <button onClick={() => setView("desk")}>Back to the promises</button>}
          {view !== "note" && <button onClick={() => setView("note")}>Write the Monday note</button>}
          {view !== "own" && <button onClick={() => setView("own")}>Use my own plan</button>}
          <button onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {view === "own" && <OwnPlan texts={texts} onUse={(t) => { setState(fresh(t)); setPicked(null); setView("desk"); }} />}
        {view === "note" && <NoteView base={base} plan={plan} run={run} changes={changes} />}
        {view === "desk" && (
          <>
            <section className="verdict">
              <h2 className={top.bad ? "bad" : "good"} aria-live="polite">{top.text}</h2>
              {neck && (
                <p>
                  {and(neck.ids.map(who))} {neck.ids.length === 1 ? "waits" : neck.ids.length === 2 ? "both wait" : "all wait"} for one person: <b>{neck.person}</b>
                  {neck.soleFor.length > 0 && <>, the only one who may approve {and(neck.soleFor)}</>}. {neck.ids.length === 1 ? "The wait is" : "Their waits add up to"} {days(neck.count)}.
                </p>
              )}
              {holds.map((h) => (
                <p key={h.service}>
                  {and(h.ids.map(who))} {h.ids.length === 1 ? "waits" : "wait"} for the error budget of <b>{h.service}</b>. Only security and
                  reliability work may merge{h.until && ` until ${short(h.until)}`}, whoever does the work.
                </p>
              ))}
              {broke.length > 0 && (
                <p className="broke">
                  {news ? "The plan no longer holds. " : "That change breaks something. "}
                  {broke.map((w) => `${w.id} for ${w.customer}: ${sayStatus(run, w)}.`).join(" ")}
                </p>
              )}
              {noWay.length > 0 && (
                <p>
                  <b>{and(noWay.map((w) => w.id))}</b> cannot merge: there is no second person who may approve {noWay.length === 1 ? "it" : "them"}.
                </p>
              )}
              {gaps.map((g) => <p key={g} className="broke">{g}</p>)}
              {top.bad && firstLate && <button className="main ask" onClick={() => setAsked((n) => n + 1)}>Find the smallest change</button>}
              {steps.length > 0 && (
                <ul className="chips" aria-label="Changes made">
                  {steps.map((s, i) => (
                    <li key={i} className={s.change.type === "outage" || s.change.type === "out" ? "event" : ""}>
                      {sayChange(s.change, base)}{!s.fits && " (no longer fits, left out)"}
                      <button aria-label={`Undo: ${sayChange(s.change, base)}`} onClick={() => undo(i)}>Undo</button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <div className="desk">
              <Board plan={plan} run={run} rows={rows} shown={shown} onPick={pick} />
              {shown && <Detail key={shown} plan={plan} run={run} id={shown} allowed={allowed} onChange={(c) => { setPicked(shown); add(c); window.scrollTo({ top: 0, behavior: "smooth" }); }} />}
            </div>
            <Advice asked={asked} onShow={pick} plan={plan} run={run} allowed={allowed} floor={floor}
              onAllowed={(a) => setState((s) => ({ ...s, allowed: a }))}
              onFloor={(f) => setState((s) => ({ ...s, floor: f }))}
              onUse={(list) => { add(...list); setPicked(null); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
            <Events key={texts.people + texts.rules} plan={plan} onEvent={(c) => { add(c); setPicked(null); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
            <People plan={plan} run={run} />
          </>
        )}
      </main>
      <footer>
        All customers, teams and work are invented. Everything runs in this browser and nothing you enter is sent.
        Next releases for self-hosted customers: {plan.rules.cuts.map(short).join(", ") || "none planned"}.
      </footer>
    </>
  );
}
