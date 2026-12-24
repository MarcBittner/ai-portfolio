import { useCallback, useEffect, useRef, useState } from "react";
import { post } from "./api";
import { Controls } from "./Controls";
import { Members } from "./Members";
import { OwnClaims } from "./OwnClaims";
import { Runbook } from "./Runbook";
import { Timeline } from "./Timeline";
import type { Plan, Report } from "./types";
import { changed, FRESH, load, num, save, slug, some, type State, type Tab, tabOf, TABS } from "./view";


export function App() {
  const [state, setState] = useState<State>(load);
  const [r, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [tab, setTab] = useState<Tab>(() => tabOf(location.hash));
  const latest = useRef(0);
  const nav = useRef<HTMLElement>(null);

  // each tab has its own address, so the back button leads to the tab before and not off the page
  useEffect(() => {
    const follow = () => setTab(tabOf(location.hash));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const show = (t: Tab) => { if (t !== tab) { location.hash = slug(t); setTab(t); } };
  const jump = (t: Tab) => { show(t); requestAnimationFrame(() => nav.current?.scrollIntoView({ block: "start", behavior: "smooth" })); };

  const run = useCallback((s: State) => {
    const mine = ++latest.current;
    setBusy(true);
    post<Report>("/api/run", { plan: s.plan, claims: s.claims })
      .then((x) => { if (mine === latest.current) { setReport(x); setError(""); } })
      .catch((e: Error) => mine === latest.current && setError(e.message))
      .finally(() => mine === latest.current && setBusy(false));
  }, []);
  useEffect(() => { save(state); run(state); }, [state, run]);
  const reset = () => { setState(FRESH); show("What goes wrong"); window.scrollTo(0, 0); };

  if (!r) {
    return <main className="wait">{error
      ? <><p role="alert">{error}</p><div className="row"><button onClick={() => run(state)}>Try again</button><button className="quiet" onClick={reset}>Reset sample data</button></div></>
      : <p>Playing four weeks of claims through both services ...</p>}</main>;
  }
  // what the controls show: the plan as last changed, also while its run is on the way or was refused
  const plan = state.plan ?? r.plan;
  const change = (part: Partial<Plan>) => setState((s) => changed(s, s.plan ?? r.plan, part));
  const v = r.verdict;
  const tone = { wrong: "bad", unfinished: "warn", blind: "warn", luck: "warn", "no-way-back": "warn", go: "good", back: "good" }[v.kind];

  return (
    <>
      <header>
        <div className="top">
          <h1>Can members' deductible balances move to the new service without a wrong answer?</h1>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
        <p className="lead">
          For the engineer who has to replace a live service. The old one keeps one balance row per family and overwrites it. The new one keeps every claim.
          This page plays {state.claims ? "your claims" : "four weeks of invented claims"} through both and checks each answer a clinic would get.
          The green button is the next step. You can also change the days of the plan yourself.
        </p>
      </header>
      <main aria-busy={busy}>
        {error && <p className="error" role="alert">{error} The result below is from the plan before.{error.includes("again") && <> <button className="quiet" onClick={() => run(state)}>Try again</button></>}</p>}
        <section className={`verdict ${tone}`} aria-label="Verdict" aria-live="polite">
          <div>
            <h2>{v.title}</h2>
            <p>{v.text}</p>
            <div className="row">
              {v.fix && <button className="main" disabled={busy} onClick={() => change(v.fix!)}>{v.fix_label}</button>}
              {(v.kind === "go" || v.kind === "back") && <button className="main" onClick={() => jump("Runbook")}>Read the runbook</button>}
              {state.undo.length > 0 && <button className="quiet" disabled={busy}
                onClick={() => setState((s) => ({ ...s, plan: s.undo[s.undo.length - 1] ?? s.plan, undo: s.undo.slice(0, -1) }))}>Undo</button>}
            </div>
            {v.fix && v.after !== null && v.before > 0 && <p className="hint">Tried on the same claims: {num(v.before)} wrong answers become {num(v.after)}.</p>}
          </div>
          <dl>
            <div className={r.wrong.move ? "alarm" : ""}><dt>Wrong because of the move</dt><dd>{num(r.wrong.move)} <small>of {num(r.answers.old + r.answers.new)}</small></dd></div>
            <div><dt>Wrong from old faults</dt><dd>{num(r.wrong.old)} <small>{num(r.today.wrong)} if nobody moves</small></dd></div>
          </dl>
        </section>
        <div className="plan">
          <Timeline r={r} />
          <Controls plan={plan} days={r.days} change={change} />
        </div>
        <nav ref={nav} aria-label="Views">{TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => show(t)}>{t}</button>)}</nav>
        {tab === "What goes wrong" && (
          <section>
            {!r.causes.length && <p>No answer is wrong in these four weeks.</p>}
            <ul className="causes">{[...r.causes].sort((a, b) => Number(b.move) - Number(a.move) || b.answers - a.answers).map((c) => (
              <li key={c.id} className={c.move ? "move" : ""}><b>{num(c.answers)}</b><span>{c.text}.</span></li>))}</ul>
            <p className="hint">{some(r.members, "member")}, {num(r.claims)} claim messages from before 2 November and {num(r.live)} in the four weeks after.
              An answer is right when it equals the sum of the newest version of each claim, by year of service, cut at the limits of $1,500 and $6,000 for a person and twice that for a family.</p>
          </section>
        )}
        {tab === "Members" && <Members r={r} claims={state.claims} />}
        {tab === "Runbook" && <Runbook r={r} />}
        {tab === "Your own claims" && <OwnClaims claims={state.claims} use={(claims) => { setState((s) => ({ ...s, claims })); show("What goes wrong"); window.scrollTo(0, 0); }} />}
      </main>
      <footer>{state.claims ? "You are looking at your own claims. " : "The health plan, its members and claims are invented. "}Both services are small programs with a database each, run anew for each plan. Nothing you enter is stored on the server.</footer>
    </>
  );
}
