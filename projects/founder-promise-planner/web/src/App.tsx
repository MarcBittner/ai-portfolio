import { useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { checkPlan } from "./check";
import { nextMonday, show, weekDays } from "./dates";
import { advanceWeek, best, options, schedule, shortage, slip, solve, type Answer, type Bar } from "./engine";
import { DateField, NumberField } from "./fields";
import { NoteReader, PromiseForm } from "./Promises";
import { SAMPLE, SAMPLE_NOTE } from "./sample";
import { Timeline } from "./Timeline";
import type { Plan, Pledge } from "./types";
import { answerText, decisionNote, holdsText, logLine, money, plural, shortageText, whyText } from "./view";
import { Ways } from "./Ways";
import { YourData } from "./YourData";

interface State { plan: Plan; log: string[]; note: string }
const START: State = { plan: SAMPLE, log: [], note: SAMPLE_NOTE };
const KEY = "founder-promise-planner";

function load(): State {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "");
    const { plan } = checkPlan(raw.plan);
    if (plan) return { plan, log: Array.isArray(raw.log) ? raw.log.map(String) : [], note: String(raw.note ?? "") };
  } catch { /* nothing saved, or not readable: start with the sample */ }
  return START;
}

const TABS = ["Plan", "Ways to build", "Your data"] as const;

const slug = (t: string) => "#" + t.toLowerCase().replaceAll(" ", "-");
const tabOf = () => TABS.find((t) => slug(t) === location.hash) ?? "Plan";
const setTab = (t: (typeof TABS)[number]) => { if (t !== tabOf()) location.hash = slug(t); };

export function App() {
  const [state, setState] = useState(load);
  const [past, setPast] = useState<State[]>([]);
  const [tab, showTab] = useState(tabOf);
  const [refused, setRefused] = useState<string[]>([]);
  const [round, setRound] = useState(0);
  const alert = useRef<HTMLDivElement>(null);
  const settled = useRef(-Infinity);
  const verdict = useRef<HTMLElement>(null);
  const { plan, log } = state;

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the plan lasts as long as the page */ }
  }, [state]);

  useEffect(() => {
    const back = () => { showTab(tabOf()); scrollTo(0, 0); };
    addEventListener("hashchange", back);
    return () => removeEventListener("hashchange", back);
  }, []);
  useEffect(() => { if (refused.length) alert.current?.scrollIntoView({ block: "center" }); }, [refused]);

  const change = (next: Plan, line?: string): boolean => {
    const { errors } = checkPlan(next);
    setRefused(errors);
    if (errors.length) return false;
    if (line) settled.current = performance.now();
    setPast((p) => [...p.slice(-29), state]);
    setState((s) => ({ ...s, plan: next, log: line ? [...s.log, line] : s.log }));
    return true;
  };
  const look = () => requestAnimationFrame(() => verdict.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }));

  const result = useMemo(() => {
    const solution = solve(plan);
    if (solution) return { holds: true as const, solution, bars: schedule(plan, solution) };
    const kept = best(plan);
    const partial = kept && { ...plan, promises: kept.kept };
    return { holds: false as const, why: shortage(plan)!, answers: options(plan), partial, kept, bars: kept ? schedule(partial!, kept.solution) : [] };
  }, [plan]);

  const addPromise = (p: Pledge) => {
    if (change({ ...plan, promises: [...plan.promises, p] }, `Asked: ${p.customer} by ${show(p.date)}.`)) { look(); return true; }
    return false;
  };
  const choose = (a: Answer) => { if (change(a.plan, logLine(plan, a))) look(); };
  const late = (b: Bar) => {
    if (change(slip(plan, b), `${b.piece.name} took a day longer.`)) look();
  };

  const undo = () => { setState(past.at(-1)!); setPast(past.slice(0, -1)); setRefused([]); setRound(round + 1); if (tab === "Plan") look(); };
  // A decision moves the page. The second half of a double click must not land on whatever is there now.
  const steady = (e: MouseEvent) => { if (performance.now() - settled.current < 400) { e.preventDefault(); e.stopPropagation(); } };

  return (
    <>
      <header className="top">
        <div>
          <h1>Founder Promise Planner</h1>
          <p>For the first engineer in a new company. The founder has promised a customer something on a call. Can you keep it, what may be built the quick way, and what do you tell the customer? Start with "Read the note".</p>
        </div>
        <div className="row">
          <button disabled={!past.length} onClick={undo}>Undo</button>
          <button onClick={() => { setPast((p) => [...p.slice(-29), state]); setState(START); setRefused([]); setTab("Plan"); setRound(round + 1); }}>Reset sample data</button>
        </div>
      </header>
      <nav className="tabs" aria-label="Screens">
        {TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}
      </nav>
      <main key={round} onClickCapture={steady}>
        {refused.length > 0 && (
          <div ref={alert} className="refused" role="alert">
            <strong>Not changed.</strong> {refused.slice(0, 4).join(" ")}
            <button onClick={() => setRefused([])}>Close</button>
          </div>
        )}
        {tab === "Ways to build" && <Ways plan={plan} change={change} />}
        {tab === "Your data" && <YourData plan={plan} change={(p) => { const ok = change(p); if (ok) { setState((s) => ({ ...s, log: [] })); setTab("Plan"); } return ok; }} />}
        {tab === "Plan" && (
          <div className="plan">
            <div className="left">
              <NoteReader plan={plan} note={state.note} setNote={(note) => setState((s) => ({ ...s, note }))} add={addPromise} />
              <Promises plan={plan} change={change} />
            </div>
            <div className="right">
              <section ref={verdict} className={`verdict ${result.holds ? "yes" : "no"}`} aria-live="polite">
                {result.holds ? (
                  <><h2>{plan.promises.length ? `Yes. ${plan.promises.length === 1 ? "The promise holds" : `${plan.promises.length === 2 ? "Both" : `All ${plan.promises.length}`} promises in the plan hold`}.` : "No promises yet."}</h2>
                    <p>{holdsText(plan, result.solution)}</p></>
                ) : (
                  <><h2>Not as promised.</h2><p>{shortageText(plan, result.why)}</p></>
                )}
                {past.length > 0 && <button className="near" onClick={undo}>Undo</button>}
              </section>
              {!result.holds && <Answers plan={plan} answers={result.answers} choose={choose} />}
              <section>
                <h2>{result.holds ? "The weeks ahead" : "What still fits"}</h2>
                {!result.holds && <p className="soft">{result.kept
                  ? `Without ${plan.promises.filter((p) => !result.kept!.kept.includes(p)).map((p) => p.customer).join(" and ")}, this plan holds. It keeps every signed promise and as much yearly money as possible.`
                  : "Not even the signed promises fit together. Choose an answer above, or change the plan."}</p>}
                <Timeline plan={result.holds ? plan : result.partial ?? plan} bars={result.bars} />
                <Settings plan={plan} change={change} />
                <p className="soft">Working days are Monday to Friday. Public holidays are not taken out: lower the build days if there are some.</p>
              </section>
              {result.holds && (
                <>
                  <Week plan={plan} bars={result.bars} late={late}
                    next={() => change(advanceWeek(plan, result.bars), `Week of ${show(plan.from)} went as planned.`)} />
                  <Note text={decisionNote(plan, result.solution, result.bars, log)} />
                </>
              )}
            </div>
          </div>
        )}
      </main>
      <footer>The sample customers and numbers are invented. Your plan stays in this browser.</footer>
    </>
  );
}

function Settings({ plan, change }: { plan: Plan; change: (p: Plan) => boolean }) {
  return (
    <div className="settings">
      <DateField label="Plan from" value={plan.from} set={(from) => change({ ...plan, from })} />
      <DateField label="Shortcuts repaid by" value={plan.until} set={(until) => change({ ...plan, until })} />
      <NumberField label="Build days a week" value={plan.buildDays} min={0.25} max={10} set={(buildDays) => change({ ...plan, buildDays })} />
      <NumberField label="Support days a week, each customer" value={plan.support} min={0} max={5} set={(support) => change({ ...plan, support })} />
    </div>
  );
}

function Answers({ plan, answers, choose }: { plan: Plan; answers: Answer[]; choose: (a: Answer) => void }) {
  const [all, setAll] = useState(false);
  const whys = useMemo(() => new Map(answers.map((a) => [a, whyText(plan, a)])), [plan, answers]);
  const dates = answers.filter((a) => a.kind !== "hands" && a.kind !== "door");
  const shown = all ? answers : [...dates.slice(0, 4), ...answers.filter((a) => !dates.includes(a))];
  return (
    <section>
      <h2>What we can say instead</h2>
      <p className="soft">Each answer below was planned through to {show(plan.until)} and holds. Later dates come first, the one that delays the least money on top. Customers who have signed come after those who have not. A part counts as an equal share of the yearly worth.</p>
      {!answers.length && <p>No single answer fits before {show(plan.until)}. Remove a promise, add build days, or give shortcuts more time to be repaid.</p>}
      <ol className="answers">
        {shown.map((a, i) => {
          const t = answerText(plan, a), why = whys.get(a);
          return (
            <li key={t.title} className={a.kind}>
              <div>
                {i === 0 && a === dates[0] && <span className="tag">Try this first</span>}
                {a.kind === "door" && <span className="tag bad">Not advised: one-way door</span>}
                <h3>{t.title}</h3>
                <p>{t.detail}</p>
                {why && <p className="soft">{why}</p>}
              </div>
              <button className={i === 0 && a === dates[0] ? "main" : ""} onClick={() => choose(a)}>{t.button}</button>
            </li>
          );
        })}
      </ol>
      {shown.length < answers.length && <button onClick={() => setAll(true)}>Show {answers.length - shown.length} more</button>}
    </section>
  );
}

function Promises({ plan, change }: { plan: Plan; change: (p: Plan, line?: string) => boolean }) {
  const [open, setOpen] = useState<string | null>(null);
  const save = (p: Pledge) => {
    const known = plan.promises.some((x) => x.id === p.id);
    const ok = change({ ...plan, promises: known ? plan.promises.map((x) => (x.id === p.id ? p : x)) : [...plan.promises, p] });
    if (ok) setOpen(null);
    return ok;
  };
  return (
    <section>
      <h2>Promises already made</h2>
      <ul className="promises">
        {[...plan.promises].sort((a, b) => a.date.localeCompare(b.date)).map((p) => (
          <li key={p.id}>
            {open === p.id ? <PromiseForm plan={plan} start={p} save={save} button="Save promise" cancel={() => setOpen(null)} /> : (
              <>
                <div className="row spread"><strong>{p.customer}</strong><span className={p.signed ? "tag ok" : "tag"}>{p.signed ? "Signed" : "Not signed"}</span></div>
                <p>{show(p.date)}, {money(p.worth)} a year</p>
                <p className="soft">{p.needs.map((n) => plan.pieces.find((x) => x.id === n.piece)!.name
                  + (n.strict ? " (proper only)" : "") + (n.by ? ` (${show(n.by)})` : "")).join(", ")}</p>
                <div className="row">
                  <button onClick={() => setOpen(p.id)}>Edit</button>
                  <button aria-label={`Remove ${p.customer}`} onClick={() => change({ ...plan, promises: plan.promises.filter((x) => x.id !== p.id) }, `${p.customer} taken out of the plan.`)}>Remove</button>
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      {open === "new"
        ? <PromiseForm plan={plan} save={save} button="Save promise" cancel={() => setOpen(null)} />
        : <button onClick={() => setOpen("new")}>Add a promise by hand</button>}
    </section>
  );
}

function Week({ plan, bars, late, next }: { plan: Plan; bars: Bar[]; late: (b: Bar) => void; next: () => void }) {
  const days = weekDays(plan.from), last = checkPlan({ ...plan, from: nextMonday(plan.from) }).errors.length > 0;
  const now = bars.filter((b) => b.start < days - 1e-6);
  return (
    <section>
      <h2>This week</h2>
      {!now.length && <p>Nothing is due. This week is free.</p>}
      <ol className="week">
        {now.map((b) => (
          <li key={b.piece.id + b.kind}>
            <div><strong>{b.piece.name}</strong><p>{b.kind === "payback" ? "Replace the shortcut with the proper way" : b.way.label}, {plural(b.days, "day")}{b.finish > days + 1e-6 ? ", continues next week" : ""}</p></div>
            <button aria-label={`${b.piece.name} takes a day longer`} onClick={() => late(b)}>Takes a day longer</button>
          </li>
        ))}
      </ol>
      {last ? <p className="soft">This is the last week of the plan. Set "Shortcuts repaid by" to a later date to go on.</p>
        : <button onClick={next}>Week went as planned, go to {show(nextMonday(plan.from))}</button>}
    </section>
  );
}

function Note({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const box = useRef<HTMLPreElement>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch {
      const range = document.createRange();
      range.selectNodeContents(box.current!);
      getSelection()?.removeAllRanges();
      getSelection()?.addRange(range);
      setSaid("Selected. Press Ctrl+C or Cmd+C to copy.");
    }
  };
  useEffect(() => setSaid(""), [text]);
  return (
    <section>
      <div className="row spread"><h2>Decision note for the founder</h2><div className="row"><span role="status" className="soft">{said}</span><button onClick={copy}>Copy decision note</button></div></div>
      <pre ref={box} className="note">{text}</pre>
    </section>
  );
}
