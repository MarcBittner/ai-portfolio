import { useCallback, useEffect, useRef, useState } from "react";
import { getNote, getPlan, getSample } from "./api";
import { Detail } from "./Detail";
import { list, MAX_WEEKS, newProject, readWeeks, savedState, w, whatChanged } from "./logic";
import type { Choice, Control, Cost, Note, Plan, Row, Sample, Shown, State } from "./types";

const KEY = "phi-path-build-planner";
const MAX_PROJECTS = 12;
const SHORT: Record<string, string> = {
  no_agreement: "supplier without agreement", mixed_clients: "clients mixed in one index",
  lost_identity: "nobody can see who asked", unsigned_write: "model text enters the record unsigned",
  employer_sees: "employer can work out who it is", left_country: "patient data leaves the country",
};
const DECISION = { go: "Goes live", wait: "Waits", hold: "On hold" };

function store(s: State | null) {
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch { /* private windows may refuse; the page still works */ }
}

function stored(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}

function NumberBox({ value, label, onValue }: { value: number; label: string; onValue: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const [error, setError] = useState("");
  useEffect(() => { setText(String(value)); setError(""); }, [value]);
  return (
    <span className="number">
      <input
        aria-label={label} inputMode="decimal" value={text} aria-invalid={!!error}
        onChange={(e) => {
          setText(e.target.value);
          const n = readWeeks(e.target.value);
          setError(typeof n === "string" ? n : "");
          if (typeof n === "number") onValue(n);
        }}
        onBlur={() => { if (error) { setText(String(value)); setError(""); } }}
      />
      {error && <small className="error" role="alert">{error}</small>}
    </span>
  );
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [designs, setDesigns] = useState<Shown[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [changed, setChanged] = useState("");
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);
  const [slow, setSlow] = useState(false);
  const [picked, setPicked] = useState(location.hash.slice(1));
  const [fresh, setFresh] = useState("");
  const [note, setNote] = useState<Note | null>(null);
  const [noteState, setNoteState] = useState<"" | "busy" | "copied" | string>("");
  const last = useRef<Plan | null>(null);
  const writing = useRef<AbortController | null>(null);

  useEffect(() => {
    if (sample) return;
    getSample().then((s) => { setSample(s); setState(savedState(stored(), s)); setError(""); }).catch((e) => setError(e.message));
  }, [again, sample]);

  useEffect(() => {
    const back = () => setPicked(location.hash.slice(1));
    addEventListener("hashchange", back);
    return () => removeEventListener("hashchange", back);
  }, []);

  useEffect(() => {
    if (!state || !sample) return;
    store(state);
    writing.current?.abort();
    setNote(null);
    setNoteState("");
    if (!state.projects.length) { setPlan(null); setDesigns([]); last.current = null; return; }
    const stop = new AbortController();
    const long = setTimeout(() => setSlow(true), 900);
    const wait = setTimeout(() => {
      getPlan(state, stop.signal).then((r) => {
        setChanged(last.current && r.plan ? whatChanged(last.current, r.plan, sample.fixes) : "");
        last.current = r.plan;
        setPlan(r.plan);
        setDesigns(r.designs);
        setError("");
      }).catch((e) => { if (!stop.signal.aborted) setError(e.message); })
        .finally(() => { if (!stop.signal.aborted) { clearTimeout(long); setSlow(false); } });
    }, last.current ? 150 : 0);
    return () => { clearTimeout(wait); clearTimeout(long); setSlow(false); stop.abort(); };
  }, [state, sample, again]);

  const edit = useCallback((f: (s: State) => State) => setState((s) => (s ? f(s) : s)), []);
  const setItem = (id: string, change: { text?: string; choice?: Choice }) =>
    edit((s) => ({ ...s, projects: s.projects.map((p) => (p.id === id ? { ...p, ...change } : p)) }));
  const pick = (id: string) => {
    if (location.hash.slice(1) !== id) location.hash = id;
    setPicked(id);
    // On a phone the detail is below the list. On a wide screen its top may have scrolled out of view.
    setTimeout(() => {
      const box = document.getElementById("detail");
      if (box && (matchMedia("(max-width: 900px)").matches || box.getBoundingClientRect().top < 0))
        box.scrollIntoView({ behavior: "smooth" });
    }, 60);
  };

  if (!sample || !state)
    return (
      <main className="loading">
        {error ? <><p className="error" role="alert">{error}</p><button onClick={() => setAgain((n) => n + 1)}>Try again</button></>
          : <p>Loading the designs.</p>}
      </main>
    );

  const fix = (id: string) => sample.fixes.find((f) => f.id === id)?.name ?? id;
  const names = (ids: string[]) => list(ids.map(fix));
  const setWeeks = (n: number) => edit((s) => ({ ...s, weeks: n }));
  const setCost = (id: string, c: Partial<Cost>) =>
    edit((s) => ({ ...s, costs: { ...s.costs, [id]: { ...s.costs[id], ...c } } }));

  const reset = () => {
    store(null);
    last.current = null;
    setChanged("");
    setFresh("");
    setState({ weeks: sample.weeks, costs: sample.costs, projects: sample.projects });
    history.replaceState(null, "", " ");
    setPicked("");
    scrollTo({ top: 0 });
  };
  const add = () => {
    const id = `n${Date.now().toString(36)}`;
    edit((s) => ({ ...s, projects: [...s.projects, { id, choice: "plan", text: newProject(s.projects.map((p) => p.text)) }] }));
    setFresh(id);
    pick(id);
  };
  const write = () => {
    const stop = new AbortController();
    writing.current = stop;
    setNoteState("busy");
    getNote(state, stop.signal).then((n) => { setNote(n); setNoteState(""); })
      .catch((e) => { if (!stop.signal.aborted) setNoteState(e.message); });
  };
  const copy = () => {
    if (!note) return;
    const text = [note.opening, "", ...note.projects.map((p) => `${p.name}: ${DECISION[p.decision as Row["decision"]]}. ${p.line}`), "", note.ask].join("\n");
    navigator.clipboard?.writeText(text).then(() => setNoteState("copied"), () => setNoteState("The browser did not allow copying. Select the text and copy it."))
      ?? setNoteState("The browser did not allow copying. Select the text and copy it.");
  };

  const at = state.projects.find((p) => p.id === picked) ?? state.projects[0];
  const shown = at && designs.find((d) => d.id === at.id);
  const go = plan?.projects.filter((r) => r.decision === "go").length ?? 0;
  const unread = designs.filter((d) => d.error).length;

  return (
    <main>
      <header>
        <div>
          <h1>Which AI projects may go live, and which safeguard do we build once?</h1>
          <p>
            For the head of AI engineering at a company that runs health centers for employers. The app follows patient data
            through each project's design and shows what stops it from going live. Then it spends your architect weeks where
            they return the most staff hours.
          </p>
          <p><b>Start here:</b> press a project, or change the weeks. The projects and their numbers are invented.</p>
        </div>
      </header>

      {error && (
        <p className="error bar" role="alert">
          {error} What you see may be out of date. <button onClick={() => setAgain((n) => n + 1)}>Try again</button>
        </p>
      )}

      <section className="decision" id="advice" aria-label="The advice">
        <div className="weeks">
          <span>Architect weeks this quarter</span>
          <div>
            <button aria-label="One week less" disabled={state.weeks <= 0} onClick={() => setWeeks(Math.max(0, state.weeks - 1))}>−</button>
            <NumberBox value={state.weeks} label="Architect weeks" onValue={setWeeks} />
            <button aria-label="One week more" disabled={state.weeks >= MAX_WEEKS} onClick={() => setWeeks(Math.min(MAX_WEEKS, state.weeks + 1))}>+</button>
          </div>
        </div>
        {plan?.feasible && (
          <div className="advice">
            <p className="lead">
              {plan.build.length ? <>Build once: <b>{names(plan.build)}</b>.</> : <>Build <b>nothing shared</b>. Each team fixes its own.</>}{" "}
              {go} of {plan.projects.length} projects can go live.
            </p>
            <p>
              Returns <b>{plan.hours} staff hours a week</b> for {w(plan.weeks_used)} of work.
              {plan.alone && plan.build.length > 0 && <> If each team fixes its own: {plan.alone.hours} hours, {plan.alone.live.length} projects.</>}
              {plan.musts_cost_hours > 0 && <> Your must go live marks cost {plan.musts_cost_hours} hours a week.</>}
            </p>
            {plan.more && (
              <p>
                At {w(plan.more.weeks)}: {plan.more.hours} hours
                {plan.more.build.join() !== plan.build.join()
                  ? <>, and a different build: {plan.more.build.length ? names(plan.more.build) : "nothing shared"}</> : ""}.
              </p>
            )}
            {changed && <p className="changed" role="status">{changed}</p>}
          </div>
        )}
        {plan && !plan.feasible && (
          <div className="advice">
            <p className="lead error" role="alert">The projects you marked must go live do not fit in {w(plan.weeks)}.</p>
            <p>
              {plan.musts_need_weeks != null
                ? `They need ${w(plan.musts_need_weeks)}. You are ${w(plan.musts_need_weeks - plan.weeks)} short.`
                : `One of them cannot be cleared by any safeguard on the list within ${MAX_WEEKS} weeks.`}{" "}
              Add weeks, or take a mark off.
            </p>
          </div>
        )}
        {slow && <p className="slow" role="status">Checking the designs again. This is still the earlier advice.</p>}
        {!plan && !slow && <div className="advice"><p>{state.projects.length ? "No design can be read yet." : "There is no project. Add one, or reset the sample."}</p></div>}
      </section>

      <div className="two">
        <section aria-label="Projects" id="projects">
          <h2>Projects asking to go live</h2>
          <p className="quiet">Press a project to see where its patient data goes.{unread > 0 && ` ${unread} cannot be read and ${unread === 1 ? "is" : "are"} left out of the plan.`}</p>
          <ul className="projects">
            {state.projects.map((p) => {
              const d = designs.find((x) => x.id === p.id);
              const r = plan?.projects.find((x) => x.id === p.id);
              if (!d) return null;
              return (
                <li key={p.id} className={p.id === at?.id ? "picked" : ""}>
                  <button className="open" aria-current={p.id === at?.id} onClick={() => pick(p.id)}>
                    <span className={`tag ${r?.decision ?? "unread"}`}>{r ? (plan!.feasible || r.decision === "hold" ? (r.decision === "go" && r.fixes.length ? "Fix, then live" : DECISION[r.decision]) : "Undecided") : "Cannot be read"}</span>
                    <b>{d.error ? "Unreadable design" : d.name}</b>
                    <span className="hours">{r && `${r.hours} h a week`}</span>
                    <span className="stops">
                      {d.error || (d.findings.length ? `Found: ${[...new Set(d.findings.map((f) => SHORT[f.rule]))].join("; ")}.` : "Found: nothing that stops it.")}
                    </span>
                    {r && r.decision === "go" && r.fixes.length > 0 && <span className="plan">Fix: {names(r.fixes)}, {w(r.weeks!)}.</span>}
                    {r && r.decision !== "go" && <span className="plan">{r.why}</span>}
                  </button>
                  <select aria-label={`Decision for ${d.error ? "unreadable design" : d.name}`} value={p.choice}
                    onChange={(e) => setItem(p.id, { choice: e.target.value as Choice })}>
                    <option value="plan">Planner decides</option>
                    <option value="must">Must go live</option>
                    <option value="hold">Hold</option>
                  </select>
                </li>
              );
            })}
          </ul>
          <div className="buttons">
            <button disabled={state.projects.length >= MAX_PROJECTS} onClick={add}>
              {state.projects.length >= MAX_PROJECTS ? `${MAX_PROJECTS} projects is the most` : "Add a project"}
            </button>
            <button onClick={reset}>Reset sample data</button>
          </div>
          {plan?.feasible && changed && (
            <div className="below">
              <p>{changed}</p>
              <button onClick={() => document.getElementById("advice")?.scrollIntoView({ behavior: "smooth" })}>See the advice</button>
            </div>
          )}
          {plan && !plan.feasible && (
            <div className="below">
              <p>The projects marked must go live do not fit in {w(plan.weeks)}.</p>
              <button onClick={() => document.getElementById("advice")?.scrollIntoView({ behavior: "smooth" })}>See the advice</button>
            </div>
          )}
        </section>
        {at && shown && (
          <Detail key={at.id} shown={shown} text={at.text} fixes={sample.fixes} costs={state.costs} startOpen={fresh === at.id}
            onText={(text) => setItem(at.id, { text })}
            onRemove={() => edit((s) => ({ ...s, projects: s.projects.filter((p) => p.id !== at.id) }))} />
        )}
      </div>

      {plan?.feasible && (
        <section aria-label="Build once or not">
          <h2>Build once, or leave it to each team?</h2>
          <div className="scroll">
            <table className="controls">
              <thead><tr><th>Shared safeguard</th><th>Advice</th><th>Why</th></tr></thead>
              <tbody>{plan.controls.map((c) => <ControlRow key={c.id} c={c} plan={plan} name={fix(c.id)} />)}</tbody>
            </table>
          </div>
          <details>
            <summary>Change the weeks each safeguard takes</summary>
            <div className="scroll">
              <table>
                <thead><tr><th>Safeguard</th><th>Build once</th><th>Each project</th><th>What it does</th></tr></thead>
                <tbody>
                  {sample.fixes.map((f) => (
                    <tr key={f.id}>
                      <td>{f.name}</td>
                      <td>{f.shared ? <NumberBox label={`Weeks to build ${f.name}`} value={state.costs[f.id].build} onValue={(n) => setCost(f.id, { build: n })} /> : "not shared"}</td>
                      <td><NumberBox label={`Weeks per project for ${f.name}`} value={state.costs[f.id].adopt} onValue={(n) => setCost(f.id, { adopt: n })} /></td>
                      <td>{f.what}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </section>
      )}

      {plan && (
        <section aria-label="Note" className="note">
          <h2>Note to the steering group</h2>
          <p className="quiet">
            Project names and plan figures may go to a language model for wording. The design text stays out of it.
          </p>
          <button className="main" disabled={noteState === "busy" || unread > 0} onClick={write}>
            {noteState === "busy" ? "Writing" : "Write the note"}
          </button>
          {unread > 0 && <p className="quiet">Correct or remove the unreadable design first.</p>}
          {noteState && noteState !== "busy" && noteState !== "copied" && <p className="error" role="alert">{noteState}</p>}
          {note && (
            <article>
              <p className={`source ${note.source}`}>
                {note.source === "model"
                  ? `Worded by a model (${note.label}). Its list of decisions and its figures were checked against the plan.`
                  : `Written by fixed rules, not by a model. ${note.reason}`}
              </p>
              <p>{note.opening}</p>
              <ul>{note.projects.map((p) => <li key={p.name}><b>{p.name}: {DECISION[p.decision as Row["decision"]].toLowerCase()}.</b> {p.line}</li>)}</ul>
              <p>{note.ask}</p>
              <button onClick={copy}>{noteState === "copied" ? "Copied" : "Copy the note"}</button>
            </article>
          )}
        </section>
      )}
      <footer>
        All projects, hours and weeks are invented. Your changes stay in this browser. This is a planning aid, not legal advice.
      </footer>
    </main>
  );
}

function ControlRow({ c, plan, name }: { c: Control; plan: Plan; name: string }) {
  let why: string;
  if (c.built) {
    const others = c.users!.filter((u) => !c.only_way_for!.includes(u));
    why = [
      `Used by ${list(c.users!)}: ${w(c.weeks_once!)} in all, building included.`,
      others.length ? `Without it, ${list(others)} would take ${w(c.weeks_alone!)} on ${others.length === 1 ? "its" : "their"} own.` : "",
      c.only_way_for!.length ? `Without it, ${list(c.only_way_for!)} cannot go live at all.` : "",
    ].filter(Boolean).join(" ");
  } else if (!c.could_use.length) why = "No project here needs it.";
  else {
    const who = `Would serve ${list(c.could_use)}.`;
    why = c.hours_if_built == null ? `${who} It does not fit in the weeks you have.`
      : c.hours_if_built < plan.hours ? `${who} Building it now would bring the plan down to ${c.hours_if_built} hours a week.`
        : `${who} Building it returns no more hours than the plan does now.`;
  }
  return (
    <tr>
      <td><b>{name}</b></td>
      <td><span className={`tag ${c.built ? "go" : "hold"}`}>{c.built ? "Build" : "Not now"}</span></td>
      <td>{why}</td>
    </tr>
  );
}
