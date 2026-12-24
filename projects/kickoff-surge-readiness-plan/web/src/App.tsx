import { useCallback, useEffect, useRef, useState } from "react";
import { check as askCheck, getSample, makePlan, type Problem } from "./api";
import { Evening, STATUS } from "./Evening";
import { FileDesk } from "./FileDesk";
import type { Check, Files, Plan, Scenario } from "./types";
import { diffKind, failing, holds, mins, money } from "./view";

type View = "current" | "double" | "plan";
interface Refused { id: string; title: string }
interface Saved { files: Files; day: number; turnout: number; refused: Refused[]; planning: boolean; view: View }

const KEY = "surge-plan";
function saved(): Saved | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

const NAMES: Record<View, string> = { current: "As the files stand", double: "Double everything", plan: "Smallest plan" };
const HINTS: Record<View, string> = {
  current: "No change before the games",
  double: "Every minimum and maximum times two",
  plan: "Each change is needed and can still land in time",
};

export function App() {
  const [q, setQ] = useState<Saved | null>(null);
  const [data, setData] = useState<Check | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [busy, setBusy] = useState<"" | "check" | "plan">("check");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [desk, setDesk] = useState(false);
  const [said, setSaid] = useState({ what: "", text: "" });
  const turn = useRef(0);
  const last = useRef("");
  const resetFailed = useRef(false);

  const start = useCallback(async () => {
    setBusy("check");
    setProblem(null);
    try {
      const { files } = await getSample();
      last.current = "";
      resetFailed.current = false;
      setPlan(null);
      setQ({ files, day: 0, turnout: 100, refused: [], planning: false, view: "current" });
    } catch (e) {
      resetFailed.current = true;
      setProblem(e as Problem);
      setBusy("");
    }
  }, []);

  useEffect(() => {
    const s = saved();
    if (s?.files) setQ(s);
    else void start();
  }, [start]);

  useEffect(() => {
    if (!q) return;
    try {
      sessionStorage.setItem(KEY, JSON.stringify(q));
    } catch { /* private windows may refuse storage: the page works without it */ }
    const question = JSON.stringify([q.files, q.day, q.turnout, q.refused, q.planning]);
    if (question === last.current) return;
    // A slider sends many values: wait for the last one.
    const timer = setTimeout(async () => {
      // Counted only now: a change taken back before this moment must not discard the answer on its way.
      const mine = ++turn.current;
      last.current = question;
      setProblem(null);
      setBusy("check");
      try {
        const c = await askCheck(q.files, q.turnout);
        if (mine !== turn.current) return;
        setData(c);
        if (q.planning) {
          setBusy("plan");
          const p = await makePlan(q.files, q.turnout, q.day, q.refused.map((r) => r.id));
          if (mine !== turn.current) return;
          setPlan(p);
        } else setPlan(null);
      } catch (e) {
        if (mine !== turn.current) return;
        last.current = "";
        setProblem(e as Problem);
      }
      setBusy("");
    }, data ? 250 : 0);
    return () => clearTimeout(timer);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  const again = () => {
    last.current = "";
    if (q && !resetFailed.current) setQ({ ...q });
    else void start();
  };

  if (!q || !data) {
    return <main>{problem
      ? <div className="problem" role="alert"><p>{problem.message}</p><div className="actions"><button className="go" onClick={again}>Try again</button><button onClick={() => { sessionStorage.removeItem(KEY); void start(); }}>Reset sample data</button></div></div>
      : <p className="wait">Playing the evening through…</p>}</main>;
  }

  const set = (part: Partial<Saved>) => {
    if (problem) last.current = "";
    resetFailed.current = false;
    setQ({ ...q, ...part });
  };
  const options: Record<View, Scenario | undefined> = { current: data.current, double: data.double, plan: plan?.scenario };
  const view: View = options[q.view] ? q.view : "current";
  const shown = options[view]!;
  const stale = busy !== "" || problem !== null;

  const copy = async (text: string, what: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid({ what, text: "Copied" });
    } catch {
      setSaid({ what, text: "The browser blocked copying. Select the text instead." });
    }
    setTimeout(() => setSaid({ what: "", text: "" }), 4000);
  };
  const save = () => {
    if (!plan) return;
    for (const name of ["workloads.yaml", "platform.tf"]) {
      if (plan.files[name] === q.files[name]) continue;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([plan.files[name]], { type: "text/plain" }));
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
  };

  return (
    <main>
      <header>
        <h1>Game night readiness</h1>
        <p>For the head of cloud operations: will streaming and ticketing hold through every kickoff, and what must change before the freeze on {data.freeze}?</p>
      </header>

      <div className="controls">
        <label>Today is
          <select value={q.day} onChange={(e) => set({ day: +e.target.value })}>
            {data.days.map((d, i) => <option key={d} value={i}>{d}</option>)}
          </select>
        </label>
        <label>Expected turnout <output>{q.turnout}%</output>
          <input type="range" min={50} max={200} step={5} value={q.turnout} onChange={(e) => set({ turnout: +e.target.value })} />
        </label>
        <span className="grow" />
        <button onClick={() => setDesk(!desk)} aria-expanded={desk}>{desk ? "Close files" : "Use your own files"}</button>
        <button onClick={() => { setDesk(false); void start(); }}>Reset sample data</button>
      </div>

      {problem && <div className="problem" role="alert"><p>{problem.file && <b>{problem.file}{problem.line && `, line ${problem.line}`}: </b>}{problem.message}</p><div className="actions"><button onClick={again}>Try again</button></div></div>}
      {desk && <FileDesk key={JSON.stringify(q.files).length} files={q.files} turnout={q.turnout}
        onUse={(files) => { set({ files, refused: [], planning: false, view: "current" }); setDesk(false); }} />}

      <section className={`verdict ${shown.verdict.level} ${problem ? "stale" : ""}`} aria-live="polite">
        <h2><i>{STATUS[shown.verdict.level].icon}</i>{shown.verdict.title}</h2>
        {view !== "current" && <p><b>{NAMES[view]}</b></p>}
        <ul>{shown.verdict.points.map((p) => <li key={p}>{p}</li>)}</ul>
      </section>

      <section className={stale ? "stale" : ""}>
        <div className="scroll">
          <table className="options">
            <thead><tr><th>What you could do</th><th className="n">Failing minutes, all services</th><th className="n">Cluster cost, evening</th><th className="n">Cost a game</th><th className="n">Holds up to a turnout of</th></tr></thead>
            <tbody>
              {(Object.keys(NAMES) as View[]).map((v) => {
                const o = options[v];
                return (
                  <tr key={v} className={`${v} ${v === view ? "on" : ""}`}>
                    <th scope="row">
                      {o ? <button className="pick" aria-pressed={v === view} onClick={() => set({ view: v })}>{NAMES[v]}</button>
                        : <button className="go" disabled={stale} onClick={() => set({ planning: true, view: "plan" })}>{busy === "plan" ? "Working out the plan…" : "Find the smallest plan"}</button>}
                      <small>{HINTS[v]}</small>
                    </th>
                    {o ? <>
                      <td className="n" data-l="failing min"><span className={`state ${o.verdict.level}`}><i>{STATUS[o.verdict.level].icon}</i>{mins(failing(o))}</span></td>
                      <td className="n" data-l="for the cluster">{money(o.cost)}</td>
                      <td className="n" data-l="a game">{(o.cost_per_game * 100).toFixed(1)}¢</td>
                      <td className="n holds-to" data-l="turnout at most">{holds(o.holds_to)}</td>
                    </> : <td colSpan={4} className="quiet">{busy === "plan" ? "Playing the evening through with and without each change" : ""}</td>}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <Evening check={data} scenario={shown} />
      </section>

      {(plan || q.refused.length > 0) && (
        <section className={stale ? "stale" : ""}>
          <h2>What to change, and by when</h2>
          {plan && <p>With this plan: <span className={`state ${plan.scenario.verdict.level}`}><i>{STATUS[plan.scenario.verdict.level].icon}</i>{plan.scenario.verdict.title}.</span></p>}
          {plan && plan.changes.length === 0 && <p>{plan.scenario.verdict.level === "breaks" ? "No change that is still possible would help." : "Nothing. The files already carry this evening."}</p>}
          {plan && plan.changes.length > 0 && (
            <div className="scroll">
              <table className="changes">
                <thead><tr><th>Change</th><th>Who</th><th>Start by</th><th>If you skip it</th><th /></tr></thead>
                <tbody>
                  {plan.changes.map((c) => (
                    <tr key={c.id}>
                      <td><b>{c.title}</b><small>{c.why}</small></td>
                      <td data-l="Who">{c.owner}</td>
                      <td data-l="Start by">{c.start_by}{c.today && <span className="today">today</span>}</td>
                      <td data-l="If you skip it">{c.skipped}</td>
                      <td><button disabled={stale} aria-label={`Rule out: ${c.title}`} onClick={() => set({ refused: [...q.refused.filter((r) => r.id !== c.id), { id: c.id, title: c.title }], view: "plan" })}>Rule out</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(q.refused.length > 0 || (plan?.closed.length ?? 0) > 0) && (
            <ul className="closed">
              {q.refused.map((r) => <li key={r.id}><b>Ruled out:</b> {r.title}. <button disabled={stale} onClick={() => set({ refused: q.refused.filter((x) => x.id !== r.id) })}>Allow again</button></li>)}
              {plan?.closed.map((c) => <li key={c.id}><b>Too late:</b> {c.title}, {c.text}.</li>)}
            </ul>
          )}
        </section>
      )}

      {plan && plan.changes.length > 0 && (
        <section className={stale ? "stale" : ""}>
          <h2>The change to review</h2>
          <div className="actions">
            <button className="go" disabled={stale} onClick={() => { set({ files: plan.files, refused: [], planning: false, view: "current" }); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Apply to the files and check again</button>
            <button onClick={save}>Download changed files</button>
            <button onClick={() => copy(plan.diff, "Diff")}>Copy diff</button>
            <span role="status">{said.what === "Diff" && said.text}</span>
          </div>
          {plan.diff.includes("+kind: ScaledObject") && <p className="quiet">The scheduled minimum is a KEDA cron trigger, so the cluster needs KEDA.</p>}
          <pre className="diff" tabIndex={0}>{plan.diff.split("\n").map((l, i) => <span key={i} className={diffKind(l)}>{l + "\n"}</span>)}</pre>
        </section>
      )}

      {plan && (
        <section className={stale ? "stale" : ""}>
          <h2>Note for the leadership team</h2>
          <pre className="brief">{plan.brief}</pre>
          <div className="actions"><button onClick={() => copy(plan.brief, "Note")}>Copy note</button><span role="status">{said.what === "Note" && said.text}</span></div>
        </section>
      )}
      <footer>The games, services and numbers are invented. Files you enter are used for the answer and not stored on disk.</footer>
    </main>
  );
}
