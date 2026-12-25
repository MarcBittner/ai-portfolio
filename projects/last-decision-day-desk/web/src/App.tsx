import { useEffect, useMemo, useRef, useState } from "react";
import { chain, dateOf, type Event, type Initiative, lateness } from "./engine";
import { Own } from "./Own";
import { sample } from "./sample";
import { Update } from "./Update";
import { type Ask, at, causeText, day, headline, lostSince, message, money, newDate, overrun, parts, type Picture, picture, plural, report, type State, whyNot } from "./view";
import { Waiting } from "./Waiting";

const KEY = "last-decision-day-1";
const fresh = (): State => ({ plan: sample(), events: [], today: 0, lost: [] });

function stored(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as State | null;
    if (s) {
      picture(s);
      return s;
    }
  } catch {
    // Unreadable or from an older version: the sample is the way back.
  }
  return fresh();
}

export function App() {
  const [state, setState] = useState<State>(stored);
  const [past, setPast] = useState<State[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [say, setSay] = useState("");
  const now = useMemo(() => picture(state), [state]);
  const head = headline(state, now);

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      // Private windows may refuse storage; the page then only forgets on reload.
    }
  }, [state]);

  useEffect(() => {
    const t = setTimeout(() => setSay(""), 12_000);
    return () => clearTimeout(t);
  }, [say]);

  // The list moves up after a click, so the second half of a double click would hit the next decision.
  const lastStep = useRef(0);
  const go = (next: State, words: string) => {
    if (Date.now() - lastStep.current < 500) return;
    lastStep.current = Date.now();
    setPast([...past.slice(-19), state]);
    setState(next);
    setSay(words);
  };

  /** What a change did to the launches, in words. */
  const moved = (next: State) => {
    const a = now.late, b = lateness(next.plan, next.events);
    const words = next.plan.initiatives.flatMap((i) => {
      const x = Math.max(0, a.get(i.id)!), y = Math.max(0, b.get(i.id)!);
      return x === y ? [] : [`${i.name}: ${x ? plural(x, "day") + " late" : "on time"} before, ${y ? plural(y, "day") + " late" : "on time"} now.`];
    });
    return words.length ? words.join(" ") : "No launch moves.";
  };

  const add = (events: Event[], lead: string) => {
    const next = { ...state, events: [...state.events, ...events], lost: [] };
    go(next, `${lead} ${moved(next)}`);
  };
  const decide = (id: string) => add([{ kind: "decide", option: id, day: state.today }], "Decided.");

  const week = () => {
    const next = { ...state, today: state.today + 5, lost: [] as string[] };
    next.lost = lostSince(state, next);
    go(next, next.lost.length ? "" : "A week went by. No date was lost.");
  };

  const copy = async (text: string, what: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setSay(`${what} copied.`);
    } catch {
      setSay("This browser does not allow copying.");
    }
  };

  const reset = () => {
    setOpen(null);
    go(fresh(), "The sample is back. Undo returns to what you had.");
  };

  const last = Math.max(...now.finish.values());
  const decisions = state.events.flatMap((e) => (e.kind === "decide" ? [e] : []));

  return (
    <>
      <header>
        <b>Last decision day</b>
        <span>For program managers: which launches will be late, and the last day to save each one. {state.own ? "This is your own program." : "All data is invented."}</span>
        <nav>
          <a className="button" href="#own">Use your own program</a>
          <button onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        <section className="top">
          <p className="today">Today is {day(dateOf(state.plan.start, state.today))}</p>
          <h1>{head.title}</h1>
          <p className="sub">{head.sub}</p>
          {now.asks.length > 0 && <p>Start with the first decision below. Or let a week go by and see what is lost.</p>}
          <div className="actions">
            <button className="main" onClick={week} disabled={state.today >= last}>Let a week go by</button>
            <button onClick={() => copy(report(state, now), "Monday report")}>Copy Monday report</button>
            <button disabled={!past.length} onClick={() => { setState(past[past.length - 1]); setPast(past.slice(0, -1)); setSay("Undone."); }}>Undo</button>
          </div>
          <p role="status" aria-live="polite" className="say">{say}</p>
          {state.lost.length > 0 && (
            <div className="lost">
              <b>Too late since last week.</b>
              <ul>
                {state.lost.map((t) => <li key={t}>{t}</li>)}
              </ul>
            </div>
          )}
        </section>

        <div className="two">
          <section>
            <h2>Get these decisions, in this order</h2>
            {now.asks.length === 0 && <p>Nothing to ask for.</p>}
            <ol className="asks">
              {now.asks.map((a) => <AskCard key={a.option.id} ask={a} state={state} onDecide={() => decide(a.option.id)} onCopy={() => copy(message(state, a), `Message to ${a.option.decider}`)} />)}
            </ol>
            {now.slipping.length > 0 && (
              <>
                <h3>Give these new dates now</h3>
                <ul className="done">
                  {now.slipping.map((i) => <li key={i.id}><b>{i.name}:</b> {newDate(state, now, i)}. No open decision that is worth its cost keeps the old date.</li>)}
                </ul>
              </>
            )}
            {decisions.length > 0 && (
              <>
                <h3>Decided</h3>
                <ul className="done">
                  {decisions.map((e) => (
                    <li key={e.option}>{at(state, e.day)}: {state.plan.options.find((o) => o.id === e.option)!.label}</li>
                  ))}
                </ul>
              </>
            )}
          </section>
          <Waiting state={state} />
        </div>

        <section>
          <h2>All initiatives</h2>
          <p>The forecast follows the work through every team it waits for. Open one to see the way to its launch and to read its weekly update.</p>
          <div className="list">
            <div className="line heads" aria-hidden="true"><span>Initiative</span><span>Reports</span><span>Promised</span><span>Forecast</span><span>What holds it</span></div>
            {[...state.plan.initiatives].sort((a, b) => Math.max(0, now.late.get(b.id)!) - Math.max(0, now.late.get(a.id)!)).map((i) => (
              <Line key={i.id} initiative={i} state={state} now={now} open={open === i.id} onToggle={() => setOpen(open === i.id ? null : i.id)} onDecide={decide}
                onNews={(events) => add(events, "Taken into the plan.")}
                onText={(update) => setState({ ...state, plan: { ...state.plan, initiatives: state.plan.initiatives.map((x) => (x.id === i.id ? { ...x, update } : x)) } })} />
            ))}
          </div>
        </section>

        <Own plan={state.plan} onTake={(plan) => { setOpen(null); go({ plan, events: [], today: 0, lost: [], own: true }, "Your program is in. The answer stands at the top."); scrollTo({ top: 0 }); }} />
      </main>
    </>
  );
}

function AskCard({ ask, state, onDecide, onCopy }: { ask: Ask; state: State; onDecide: () => void; onCopy: () => void }) {
  const d = parts(dateOf(state.plan.start, ask.last));
  const left = ask.last - state.today;
  return (
    <li>
      <div className="sheet" aria-label={`Last day: ${d.weekday} ${d.day} ${d.month}`}><i>{d.weekday}</i><b>{d.day}</b><i>{d.month}</i></div>
      <div>
        <p className="what">{ask.option.label}</p>
        <p>
          <b>{ask.option.decider}</b> decides. {!ask.holds ? "Too late to save the date, but it still makes the delay shorter." : left === 0 ? "Today is the last day." : `${plural(left, "working day")} left.`} Costs {money(ask.option.cost_k)}.
        </p>
        <p>{ask.holds ? "Saves" : "Shortens"} {ask.saves.map((x) => `${x.initiative.name}, ${plural(x.days, "day")} ${ask.holds ? "late without it" : "less late"}, ${money(x.cost_k)}`).join("; ")}.</p>
        <div className="actions">
          <button className="main" onClick={onDecide}>They said yes</button>
          <button onClick={onCopy}>Copy message</button>
        </div>
      </div>
    </li>
  );
}

interface LineProps {
  initiative: Initiative;
  state: State;
  now: Picture;
  open: boolean;
  onToggle: () => void;
  onDecide: (id: string) => void;
  onNews: (e: Event[]) => void;
  onText: (t: string) => void;
}

function Line({ initiative: i, state, now, open, onToggle, onDecide, onNews, onText }: LineProps) {
  const late = now.late.get(i.id)!;
  const end = now.finish.get(i.launch)!;
  const steps = chain(state.plan, state.events, i.id);
  const taken = new Set(state.events.flatMap((e) => (e.kind === "decide" ? [e.option] : [])));
  const others = state.plan.options.filter((o) => !taken.has(o.id) && !now.best.options.includes(o.id) && steps.some((t) => t.id === o.task));
  return (
    <div className={open ? "item open" : "item"}>
      <button className="line" aria-expanded={open} onClick={onToggle}>
        <span className="name">{i.name}<small>{i.unit}</small></span>
        <span><em>Reports </em><b className={`tag ${i.reported}`}>{i.reported}</b></span>
        <span><em>Promised </em>{day(i.commit)}</span>
        <span><em>Forecast </em>{at(state, end)} {late > 0 ? <b className="late">{plural(late, "day")} late</b> : <b className="fine">{end < state.today ? "launched" : "on time"}</b>}</span>
        <span className="hold">{late > 0 ? causeText(state, i) : ""}</span>
      </button>
      {open && (
        <div className="detail">
          <div>
            <h3>The way to the launch</h3>
            <div className="scroll">
              <table>
                <thead><tr><th>Work</th><th>Team</th><th>Done by</th><th>Against first plan</th></tr></thead>
                <tbody>
                  {steps.map((t) => (
                    <tr key={t.id}>
                      <td>{t.name}</td>
                      <td>{t.initiative === i.id ? t.team : <b>{t.team}, for {state.plan.initiatives.find((x) => x.id === t.initiative)!.name}</b>}</td>
                      <td>{at(state, now.finish.get(t.id)!)}</td>
                      <td>{overrun(state, t) > 0 ? <b className="late">+{plural(overrun(state, t), "day")}</b> : "as planned"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {late > 0 && i.weekly_k > 0 && <p>Each week late costs {money(i.weekly_k)}. Promised for {day(i.commit)}, so {plural(late, "working day")} cost {money((late * i.weekly_k) / 5)}.</p>}
            {others.length > 0 && (
              <>
                <h3>Also possible, but not on the list</h3>
                <ul className="others">
                  {others.map((o) => (
                    <li key={o.id}>
                      <p><b>{o.label}</b>, {o.decider}, {money(o.cost_k)}. {whyNot(state, now, o)}</p>
                      <button disabled={!!o.uses && state.plan.options.some((x) => x.uses === o.uses && taken.has(x.id))} onClick={() => onDecide(o.id)}>Decide it anyway</button>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
          <Update initiative={i} state={state} now={now} onNews={onNews} onText={onText} />
        </div>
      )}
    </div>
  );
}

