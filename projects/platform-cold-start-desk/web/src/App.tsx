import { useEffect, useRef, useState } from "react";
import { type Answer, Away, type Input, get } from "./api";
import { Chart, Loops, Take } from "./Panels";
import { Team, Week } from "./Week";
import { OwnFiles } from "./OwnFiles";
import { count, list, money, sameSet } from "./view";

export default function App() {
  const [input, setInput] = useState<Input | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  const load = () => {
    get<Omit<Input, "chosen" | "hard">>("/api/sample").then((s) => { setInput({ ...s, chosen: [], hard: [] }); setRound((n) => n + 1); }, setError);
  };
  useEffect(load, []);
  useEffect(() => {
    if (!input) return;
    const mine = ++latest.current;
    setBusy(true);
    const t = setTimeout(() => {
      get<Answer>("/api/plan", input).then(
        (a) => { if (mine === latest.current) { setAnswer(a); setError(null); setBusy(false); } },
        (e) => { if (mine === latest.current) { setError(e); setBusy(false); } });
    }, 150);
    return () => clearTimeout(t);
  }, [input]);

  const change = (x: Partial<Input>) => setInput((old) => old && { ...old, ...x });
  // Built on the newest input, not on the last answer: a second click can come before the first is answered.
  const edit = (key: "chosen" | "hard", f: (old: string[]) => string[]) => setInput((old) => old && { ...old, [key]: f(old[key]) });
  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

  return (
    <>
      <header>
        <div>
          <h1>Platform cold start desk</h1>
          <p>For the lead of the team that runs compute, discovery, routing and egress. It reads your Kubernetes manifests, shows what would stop the platform from starting again after a blackout, and plans the work to fix it. The sample platform, team and costs are invented.</p>
        </div>
        <button className="quiet" onClick={load}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        {error && <p className="error" role="alert">{error.message} {answer && "The page still shows the last answer."} {(!answer || error instanceof Away) && <button onClick={() => (input ? change({}) : load())}>Try again</button>}</p>}
        {!answer && !error && <p>Reading the files…</p>}
        {input && answer && (
          <>
            <Verdict a={answer} go={go} use={() => { change({ chosen: answer.advice!.fixes.map((f) => f.id) }); go("start"); }} />
            <Chart a={answer} key={round} />
            <Loops a={answer} hard={input.hard} setChosen={(f) => edit("chosen", f)} setHard={(f) => edit("hard", f)} />
            <Week a={answer} input={input} use={() => change({ chosen: answer.advice!.fixes.map((f) => f.id) })} />
            <Team input={input} change={change} key={`t${round}`} />
            <Take a={answer} />
            <OwnFiles input={input} change={change} key={`f${round}`} />
          </>
        )}
      </main>
    </>
  );
}

function Verdict({ a, go, use }: { a: Answer; go: (id: string) => void; use: () => void }) {
  const all = a.workloads.length, adv = a.advice;
  const using = !!adv && sameSet(a.chosen, adv.fixes.map((f) => f.id));
  if (!a.loops_now)
    return (
      <section className="verdict go">
        <h2>If this region goes dark, the platform comes back by itself</h2>
        <p>By these files {all === 1 ? "the one service is" : `all ${all} services are`} ready after {count(a.minutes_now!, "minute")}. No loop holds the start.</p>
      </section>
    );
  const solved = a.chosen.length > 0 && !a.mine.loops;
  return (
    <section className={`verdict ${solved ? "go" : "stop"}`}>
      <div className="two">
        <div>
          <h2>{solved ? "With your changes, the platform comes back by itself" : "If this region goes dark tonight, the platform does not come back by itself"}</h2>
          {solved
            ? <p>All {all} services are ready after <b>{a.mine.minutes} minutes</b>. Today {a.back_now} of {all} are.{!a.mine.in_time && " That is over your target."}</p>
            : <p><b>{a.back_after} of {all} services start.</b> {count(all - a.back_after, "service")} wait for ever, held by {count(a.loops.length, "loop")} of services that need each other to start.
              {a.chosen.length > 0 && ` ${count(a.chosen.length, "change")} chosen so far.`}</p>}
          <nav><button className={solved ? "" : "main"} onClick={() => go(solved ? "take" : "loops")}>{solved ? "Get the changed files" : "Show what holds it"}</button>
            {adv && !using && <button onClick={use}>Use the advised changes</button>}</nav>
        </div>
        <div className="call">
          <h3>What to do this week</h3>
          {adv ? (
            <ul>
              {adv.staff.held.length > 0 && <li><b>Hold {list(adv.staff.held)}.</b> It copies these files, so the new site would have the same {count(a.loops_now, "loop")}.</li>}
              {adv.staff.ok
                ? <>
                    {adv.staff.paused.length > 0 && <li><b>Pause {list(adv.staff.paused)}</b> for a week. It costs {money(adv.staff.cost)}, the least that frees the right people.</li>}
                    <li><b>{count(adv.days, "day")} of work</b> for {count(new Set(Object.values(adv.staff.who)).size, "engineer")}. Then all is back in {adv.minutes} minutes.</li>
                  </>
                : <li><b>This cannot be staffed in one week.</b> {adv.staff.why_not}</li>}
            </ul>
          ) : <NoWay a={a} />}
          <button className="link" onClick={() => go("week")}>Who does what, and why</button>
        </div>
      </div>
    </section>
  );
}

export function NoWay({ a }: { a: Answer }) {
  return a.blocked.length
    ? <p><b>No allowed change opens this:</b> {a.blocked.map((b) => `${b.who} (line ${b.line}): ${b.why}`).join(" ")} Allow more kinds of change below, or solve it by hand.</p>
    : <p><b>No set of allowed changes opens every loop.</b> Allow more kinds of change below, or open the loops one by one.</p>;
}
