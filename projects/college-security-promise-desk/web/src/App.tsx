import { type RefObject, useCallback, useEffect, useRef, useState } from "react";
import { type Choices, getPlan, getSample, NO_CHOICES, type Plan, Refused, type Tables } from "./api";
import { Calls } from "./Calls";
import { Hours } from "./Hours";
import { forget, recall, remember } from "./keep";
import { NewPromise } from "./NewPromise";
import { OwnNumbers } from "./OwnNumbers";
import { Promises } from "./Promises";
import { Ways } from "./Ways";
import { changes, day, dollars, given, hours } from "./words";

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** After an answer given far down the page: the new verdict, and the way to what changed. */
function Result({ text, button, target }: { text: string; button: string; target: RefObject<HTMLDivElement | null> }) {
  const [away, setAway] = useState(false);
  const [read, setRead] = useState(false);
  useEffect(() => {
    const watch = new IntersectionObserver(([e]) => setAway(!e.isIntersecting));
    if (target.current) watch.observe(target.current);
    const timer = setTimeout(() => setRead(true), 8000);  // Then it is out of the way of the form below it.
    return () => { watch.disconnect(); clearTimeout(timer); };
  }, [target]);
  if (!away || read) return null;
  return (
    <p className="working">
      {text} <button onClick={() => target.current?.scrollIntoView({ behavior: "smooth", block: "center" })}>{button}</button>
    </p>
  );
}

interface Shown { tables: Tables; choices: Choices; plan: Plan }

export function App() {
  const [shown, setShown] = useState<Shown | null>(null);
  const [diff, setDiff] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(true);
  const [problems, setProblems] = useState<{ at: "top" | "own"; list: string[] }>({ at: "top", list: [] });
  const latest = useRef(0);
  const news = useRef<HTMLDivElement>(null);

  // The screen changes only when the server has accepted the numbers, so a refusal leaves the last good plan.
  const work = useCallback(async (at: "top" | "own", from: Shown | null, get: () => Promise<[Tables, Choices]>) => {
    const mine = ++latest.current;
    setBusy(true); setProblems({ at, list: [] });
    try {
      const [tables, choices] = await get();
      const plan = await getPlan(tables, choices);
      if (mine !== latest.current) return true;
      setShown({ tables, choices, plan });
      setDiff(from ? changes(from.plan, plan) : null);
      remember(tables, choices);
      setBusy(false);
      return true;
    } catch (e) {
      if (mine === latest.current) {
        setProblems({ at, list: e instanceof Refused ? e.problems : [String(e)] });
        setBusy(false);
      }
      return false;
    }
  }, []);

  const reset = useCallback(() => {
    forget();
    return work("top", null, async () => [await getSample(), NO_CHOICES]);
  }, [work]);

  useEffect(() => {
    const kept = recall();
    if (!kept.tables) { void reset(); return; }
    void work("top", null, async () => [kept.tables!, kept.choices]);
  }, [reset, work]);

  const choose = (next: Choices) => void work("top", shown, async () => [shown!.tables, next]);
  const top = problems.at === "top" && problems.list.length > 0 &&
    <ul className="problem" role="alert">{problems.list.map((p) => <li key={p}>{p}</li>)}</ul>;

  const plan = shown?.plan;
  const answers = shown ? given(shown.choices, shown.plan.work) : [];
  return (
    <>
      <header>
        <p className="brand">College security promise desk</p>
        {plan && <p>Four weeks from {day(plan.week_starts[0])}</p>}
        <button disabled={busy && !!plan} onClick={() => void reset()}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        {!plan && !top && <p className="fine">Planning the week.</p>}
        {!plan && top}
        {shown && plan && <>
          <p className="intro">
            For the lead of one security team that serves several colleges: which dates hold, and whom to call.
            Press what each college answers, and the plan is worked out again.
            A new request? <a href="#new">Check it before you say yes</a>.
          </p>
          <div className="verdict">
            <h1>{plan.headline}</h1>
            <p className="alone">{plan.alone}</p>
            {plan.shortage
              ? <p><b>{hours(plan.shortage.short)} short.</b> {plan.shortage.text}</p>
              : <p>On paper there are enough hours for every date. Work that one person must finish, and handovers, decide the rest.</p>}
            {(plan.spend > 0 || plan.extra > 0) && <p>
              This plan uses {[plan.spend > 0 && `${dollars(plan.spend)} of outside help`, plan.extra > 0 && `${hours(plan.extra)} extra from the team`].filter(Boolean).join(" and ")}.</p>}
            {!plan.proven && <p className="problem">This is the best plan found in the time allowed. A better one may exist.</p>}
            {plan.warnings.map((w) => <p key={w} className="problem">{w}</p>)}
          </div>
          <div ref={news}>
          {top}
          {answers.length > 0 && <div className="answers">
            <span>Your answers</span>
            {answers.map((a) => <button key={a.label} className="chip" disabled={busy} title="Take this back"
              onClick={() => choose(a.without)}>{a.label} <b aria-label="take back">×</b></button>)}
          </div>}
          {diff && <div className="diff" role="status">
            <b>What that changed</b>
            {diff.length === 0 ? <p>Nothing else had to change.</p> : <ul>{diff.map((d) => <li key={d}>{d}</li>)}</ul>}
          </div>}
          </div>
          <div className="two">
            <Calls plan={plan} choices={shown.choices} busy={busy} onChoose={choose} />
            <Hours plan={plan} />
          </div>
          <Promises plan={plan} choices={shown.choices} busy={busy} onChoose={choose} />
          <div className="two even">
            <Ways tables={shown.tables} choices={shown.choices} plan={plan} busy={busy} onChoose={choose} />
            <NewPromise tables={shown.tables} choices={shown.choices} plan={plan} busy={busy}
              onAdd={(t) => void work("top", shown, async () => [t, shown.choices])} />
          </div>
          <section aria-labelledby="take">
            <h2 id="take">Take it to the Monday meeting</h2>
            <div className="row">
              <button onClick={() => download("monday-note.txt", plan.note, "text/plain")}>Download the note</button>
              <button onClick={() => download("plan.csv", plan.file, "text/csv")}>Download the plan as CSV</button>
            </div>
            <details><summary>Read the note</summary><pre>{plan.note}</pre></details>
          </section>
          <OwnNumbers tables={shown.tables} busy={busy} problems={problems.at === "own" ? problems.list : []}
            onPlan={async (t) => {
              if (await work("own", null, async () => [t, NO_CHOICES])) window.scrollTo({ top: 0, behavior: "smooth" });
            }} />
        </>}
      </main>
      <footer>All colleges, people and hours are invented. A planning aid, not legal advice.</footer>
      {busy && plan && <p className="working" role="status">Planning again</p>}
      {!busy && plan && top && <Result key={`no ${latest.current}`} text="That could not be planned." button="See why" target={news} />}
      {!busy && plan && !top && diff && <Result key={`yes ${latest.current}`} text={plan.headline} button="See what changed" target={news} />}
    </>
  );
}
