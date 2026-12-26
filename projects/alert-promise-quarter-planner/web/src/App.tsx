import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { Days } from "./Days";
import { Extra, Note, OwnTables, Worth } from "./Extra";
import { WorkList } from "./WorkList";
import { type Quarter, best, judge } from "./plan";
import { type State, FRESH, headline, leftOut, money, over, quarter, whole } from "./view";

const KEY = "alert-promise-quarter";

function stored(): State {
  try {
    const s = { ...FRESH, ...JSON.parse(sessionStorage.getItem(KEY) ?? "{}") } as State;
    quarter(s);
    return s;
  } catch {
    return FRESH;
  }
}

export default function App() {
  const [state, setState] = useState<State>(stored);
  const [round, setRound] = useState(0);
  useEffect(() => { try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the page works without it */ } }, [state]);
  const change = (part: Partial<State>) => setState((s) => ({ ...s, ...part }));

  // The number fields answer at once, the search follows.
  const { tables, minutes, support, bigger, gone } = useDeferredValue(state);
  const q: Quarter = useMemo(() => quarter({ ...FRESH, tables, minutes, support, bigger, gone }), [tables, minutes, support, bigger, gone]);
  const plan = useMemo(() => best(q), [q]);
  const goal = useMemo(() => judge(q, plan), [q, plan]);
  const chosen = state.chosen.filter((id) => q.items.some((i) => i.id === id));
  const now = judge(q, chosen);
  const same = chosen.length === plan.length && plan.every((i) => chosen.includes(i));
  const tooMuch = over(q, chosen);
  const good = now.broken === 0 && tooMuch.length === 0;

  return (
    <main>
      <header>
        <div>
          <h1>Alert promise quarter planner</h1>
          <p>For whoever leads engineering at an emergency notification service. Sales wants features, and an alert has to reach people in minutes on the worst day too.
            See what the quarter's plan does to both, and what to say no to.</p>
        </div>
        <button className="plain" onClick={() => { setState(FRESH); setRound(round + 1); }}>Reset sample data</button>
      </header>

      <section className={`verdict ${good ? "good" : "bad"}`} aria-live="polite">
        <p className="which">{same ? "The best plan" : !state.own && String(state.chosen) === String(FRESH.chosen) ? "The draft Sales asked for" : "Your plan"}</p>
        <h2>{headline(q, now, tooMuch)}</h2>
        <p>The promise: {q.share}% of the people in an alert are reached within {q.minutes} minutes. This plan brings {money(now.value)} in revenue
          {tooMuch.length > 0 ? <>, but it does not fit the team: <b>{tooMuch.join(", ")}</b>.</> : ` and fits the team${leftOut(q, chosen)}.`}</p>
        {same ? <p><b>This is the best plan.</b> All {whole(2 ** q.items.length)} combinations of the work were compared{goal.broken > 0 && ": none that fits the team keeps the promise on more days"}.</p>
          : <p><button onClick={() => change({ chosen: plan })}>Use the best plan</button> <span>It {goal.broken ? `breaks on ${goal.broken} of ${q.days.length} modeled days` : "holds on all modeled days"} and brings {money(goal.value)}{leftOut(q, plan)}.</span></p>}
        {!state.own && String(state.chosen) !== String(FRESH.chosen) && <button className="link" onClick={() => change({ chosen: FRESH.chosen })}>Back to the draft Sales asked for</button>}
      </section>

      <section>
        <h2>What if?</h2>
        <div className="fields" key={round}>
          {!state.own && <button className="pick" aria-pressed={state.bigger === 90_000} onClick={() => change({ bigger: state.bigger === 90_000 ? null : 90_000 })}>Sales signs a customer with 90,000 people</button>}
          {!state.own && <button className="pick" aria-pressed={state.gone.includes("4")} onClick={() => change({ gone: state.gone.includes("4") ? [] : ["4"] })}>Emeka, cloud engineer, leaves</button>}
          <label>Promise in minutes <select value={state.minutes} onChange={(e) => change({ minutes: Number(e.target.value) })}>{[2, 3, 4, 5, 7, 10, 15].map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Time for support and incidents <select value={state.support} onChange={(e) => change({ support: Number(e.target.value) })}>{[10, 15, 20, 25, 30, 40, 50].map((n) => <option key={n} value={n}>{n}%</option>)}</select></label>
        </div>
      </section>

      <Days q={q} chosen={chosen} plan={plan} now={now} goal={goal} same={same} day={state.day} setDay={(day) => change({ day })} />
      <WorkList q={q} chosen={chosen} plan={plan} set={(ids) => change({ chosen: ids })} />
      <Worth q={q} plan={plan} />
      <Extra q={q} />
      <Note q={q} chosen={chosen} now={now} plan={plan} goal={goal} />
      <OwnTables key={`t${round}`} state={state} change={change} />
      <footer>The service, its customers, team and amounts are invented. The delivery times come from a simple flow model, not from a live system. All of it runs in your browser: nothing you type is sent.</footer>
    </main>
  );
}
