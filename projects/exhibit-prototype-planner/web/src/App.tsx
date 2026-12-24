import { useEffect, useMemo, useRef, useState } from "react";
import { Board } from "./Board";
import { calendarFor, inOrder, openParts, type Plan, solve } from "./engine";
import { brief, changes, mondayList, money, percent, plural } from "./explain";
import { DateField, DaysOffField, NumberField } from "./fields";
import { Detail, Numbers } from "./Detail";
import { Import } from "./Import";
import { waitsFor } from "./results";
import { sampleLog, sampleProject } from "./sample";
import { show, showYear } from "./calendar";
import { load, save } from "./store";
import type { Person, Project } from "./types";

interface Change {
  label: string;
  lines: string[];
  /** A load, reset or undo, which is not compared with the plan before it. */
  quiet?: boolean;
}

interface State {
  project: Project;
  past: Project[];
  change: Change | null;
  /** Counts loads and resets, so that every field on the page starts again from the new project. */
  round: number;
}

const firstToClose = (p: Project, plan: Plan) =>
  openParts(p).sort((a, b) => plan.last.get(a.name)!.bothOpen - plan.last.get(b.name)!.bothOpen)[0];

function dueLine(p: Project, plan: Plan, name: string): string {
  const day = plan.last.get(name)!.bothOpen;
  return day < p.today
    ? `One of the two routes for ${name} already closed on ${show(day)}.`
    : `Decide on ${name} by ${show(day)}: after that, one of its two routes would open late.`;
}

export function App() {
  const [state, setState] = useState<State>(() => ({ project: load() ?? sampleProject(), past: [], change: null, round: 0 }));
  const { project, past, change } = state;
  const plan = useMemo(() => solve(project), [project]);
  const [picked, setPicked] = useState("");
  const [copied, setCopied] = useState("");
  const [preset, setPreset] = useState({ part: "", count: 0 });
  const [jumps, setJumps] = useState(0);
  const facts = useRef<HTMLElement>(null);
  useEffect(() => save(project), [project]);
  useEffect(() => {
    if (jumps) facts.current?.scrollIntoView();
  }, [jumps]);
  useEffect(() => {
    if (preset.count) document.getElementById("bench")?.scrollIntoView();
  }, [preset.count]);

  const urgent = firstToClose(project, plan);
  const selected = project.parts.find((x) => x.name === picked && x.unknown) ?? urgent ?? project.parts.find((x) => x.unknown);
  const nextLog = plan.tests.map((t) => t.part).find((name) => sampleLog(project.parts.find((x) => x.name === name)!) && !waitsFor(plan, name));
  /** `jump` brings the headline numbers into view, for edits that remove the place they were made in. */
  const edit = (label: string, next: Project, jump = false) => {
    if (jump) setJumps(jumps + 1);
    setPreset({ ...preset, part: "" });
    const lines = changes(project, plan, next, solve(next));
    setPicked(selected?.name ?? "");
    setCopied("");
    setState({ ...state, project: next, past: [...past.slice(-30), project], change: { label, lines } });
  };
  const start = (label: string, next: Project) => {
    setPicked("");
    setCopied("");
    setPreset({ ...preset, part: "" });
    setState({ project: next, past: [...past.slice(-30), project], change: { label, lines: [], quiet: true }, round: state.round + 1 });
  };
  const select = (name: string) => {
    setPicked(name);
    if (window.innerWidth <= 1000) document.querySelector(".detail")?.scrollIntoView();
  };
  const undo = () => setState({ ...state, project: past[past.length - 1], past: past.slice(0, -1), change: { label: "Last change undone", lines: [], quiet: true } });
  const text = brief(project, plan);
  const copy = () =>
    Promise.resolve()
      .then(() => navigator.clipboard.writeText(text))
      .then(() => setCopied("Copied."), () => setCopied("This browser blocked copying. Select the text below instead."));

  const setPerson = (person: Person, patch: Partial<Person>, label: string) =>
    edit(`${person.name}: ${label}`, { ...project, people: project.people.map((x) => (x === person ? { ...x, ...patch } : x)) });
  const setLead = (name: string, key: "lead" | "work", v: number) =>
    edit(`${name}: ${v} ${key === "lead" ? "lead" : "work"} days`, {
      ...project,
      parts: project.parts.map((x) => (x.name === name ? { ...x, drawn: { ...x.drawn, [key]: v } } : x)),
    });

  const open = openParts(project).length;
  const cal = calendarFor(project);
  const over = plan.cash - project.budget;

  return (
    <>
      <header className="top">
        <div>
          <p className="over">{project.name}</p>
          <h1>Prototype it first, or take the fallback?</h1>
          <p className="lede">
            For the technical lead of a build with a fixed opening date: which unproven ideas to test, who tests them, and the last day you can still switch.
          </p>
          <p className="lede">
            {plan.onTime === 0
              ? `No call opens the doors on ${showYear(project.opening)} any more. The plan below is the cheapest way to be late, by up to ${plural(plan.worstSlip, "day")}.`
              : urgent
                ? `Doors open ${showYear(project.opening)}. ${open === 1 ? "One idea is" : `${open} ideas are`} still unproven. ${dueLine(project, plan, urgent.name)}`
                : `Doors open ${showYear(project.opening)}. No question is open.`}
          </p>
        </div>
        <div className="row">
          {nextLog && <button className="go" onClick={() => { setState({ ...state, change: null }); setPicked(nextLog); setPreset({ part: nextLog, count: preset.count + 1 }); }}>Load the {nextLog} bench log</button>}
          <button disabled={!past.length} onClick={undo}>Undo</button>
          <button onClick={() => start("Sample data is back", sampleProject())}>Reset sample data</button>
        </div>
      </header>

      <main key={state.round}>
        <section ref={facts} className="facts" aria-label="What the plan gives you">
          <div className="big">
            <span>Chance to open on time with this plan</span>
            <b>{percent(plan.onTime)}</b>
            <small>{percent(plan.untested.onTime)} if every open idea is built as drawn{plan.untested.worstSlip > 0 && `, up to ${plural(plan.untested.worstSlip, "day")} late`}. Counts only the risk in the ideas; lead times are taken to hold.</small>
          </div>
          <div>
            <span>Expected spend</span>
            <b>{money(plan.cash)}</b>
            <small className={over > 0 ? "bad" : ""}>{over > 0 ? `${money(over)} over budget` : `${money(-over)} under budget`}</small>
          </div>
          <div>
            <span>Most it can cost</span>
            <b>{money(plan.worstCash)}</b>
            <small className={plan.worstCash > project.budget ? "bad" : ""}>{plan.worstCash > project.budget ? `${money(plan.worstCash - project.budget)} over budget` : "inside the budget"}</small>
          </div>
          <div className="inputs">
            <DateField label="Planning day" value={project.today} onChange={(v) => edit(`Planning day ${show(v)}`, { ...project, today: v })} />
            <DateField label="Doors open" value={project.opening} onChange={(v) => edit(`Doors open ${show(v)}`, { ...project, opening: v })} />
            <NumberField label="A late day costs, $" value={project.slipPerDay} max={1e7} whole={false} onChange={(v) => edit(`A late day costs ${money(v)}`, { ...project, slipPerDay: v })} />
            <NumberField label="Budget, $" value={project.budget} max={1e9} whole={false} onChange={(v) => edit(`Budget ${money(v)}`, { ...project, budget: v })} />
          </div>
        </section>

        <div role="status" className="news">
          {change && (
            <div className="change">
              <b>{change.label}.</b>
              {change.lines.length > 0 ? <ul>{change.lines.map((l) => <li key={l}>{l}</li>)}</ul> : change.quiet ? null : " No call changes."}
              <div className="row">
                {!change.quiet && <button onClick={undo}>Undo this</button>}
                <button onClick={() => setState({ ...state, change: null })}>Close</button>
              </div>
            </div>
          )}
        </div>

        <div className="split">
          <div>
            <Board project={project} plan={plan} selected={selected?.name ?? ""} onSelect={select} />
            <section className="panel" aria-labelledby="todo-title">
              <h2 id="todo-title">Next ten working days</h2>
              <ul className="todo">
                {mondayList(project, plan).map((x) => <li key={x.text}><time>{show(x.day)}</time><span>{x.text}</span></li>)}
              </ul>
              {!mondayList(project, plan).length && <p>Nothing has to start before {show(cal.finish(cal.next(project.today), 10))}.</p>}
              <div className="row"><button onClick={copy}>Copy the brief for the producer</button> <span role="status">{copied}</span></div>
              <details><summary>Read the brief</summary><pre>{text}</pre></details>
            </section>
            {selected && !selected.settled && <Numbers project={project} part={selected} onEdit={edit} />}
          </div>
          {selected && <Detail project={project} plan={plan} part={selected} preset={preset} onEdit={edit} />}
        </div>

        <section className="panel" aria-labelledby="people-title">
          <h2 id="people-title">Who can run the tests</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>On the project</th><th>Person</th><th>Can test</th><th>Day rate, $</th><th>Free from</th><th>Free until</th><th>What it buys</th></tr></thead>
              <tbody>
                {project.people.map((x) => {
                  const hire = plan.hires.find((h) => h.person === x.name);
                  const mine = plan.tests.filter((t) => t.person === x.name);
                  return (
                    <tr key={x.name}>
                      <td data-label="On the project"><input type="checkbox" aria-label={`${x.name} is on the project`} checked={x.onProject} onChange={(e) => setPerson(x, { onProject: e.target.checked }, e.target.checked ? "joins the project" : "leaves the project")} /></td>
                      <td><b>{x.name}</b></td>
                      <td data-label="Can test">{x.skills.join(", ")}</td>
                      <td data-label="Day rate, $"><NumberField hideLabel label={`Day rate of ${x.name}`} value={x.rate} max={100_000} whole={false} onChange={(v) => setPerson(x, { rate: v }, `day rate ${money(v)}`)} /></td>
                      <td data-label="Free from"><DateField hideLabel label={`${x.name} is free from`} value={x.from} onChange={(v) => setPerson(x, { from: v }, `free from ${show(v)}`)} /></td>
                      <td data-label="Free until"><DateField hideLabel label={`${x.name} is free until`} value={x.until} onChange={(v) => setPerson(x, { until: v }, `free until ${show(v)}`)} /></td>
                      <td data-label="What it buys">
                        {hire
                          ? hire.saving >= 1
                            ? `Would save ${money(hire.saving)} after the day rate, testing ${hire.tests.join(" and ")}.`
                            : "Would save nothing now."
                          : mine.length
                            ? mine.map((t) => `${t.part}, ${show(t.start)} to ${show(t.end - 1)}`).join("; ")
                            : "No test booked."}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel" aria-labelledby="known-title">
          <h2 id="known-title">Known work that sets the dates</h2>
          <p>A slower supplier here pulls the last days above forward.</p>
          <DaysOffField value={project.holidays} onChange={(v) => edit(`Days off: ${v.length}`, { ...project, holidays: v })} />
          <div className="scroll">
            <table>
              <thead><tr><th>Part</th><th>Route</th><th>Waits for</th><th>Lead days</th><th>Work days</th><th>Last day to start</th></tr></thead>
              <tbody>
                {inOrder(project.parts)!.filter((x) => !x.unknown).map((x) => {
                  const last = plan.last.get(x.name)!.drawn;
                  return (
                    <tr key={x.name}>
                      <td><b>{x.name}</b></td>
                      <td data-label="Route">{x.drawn.label}</td>
                      <td data-label="Waits for">{x.needs.join(", ") || "nothing"}</td>
                      <td data-label="Lead days"><NumberField hideLabel label={`Lead days of ${x.name}`} value={x.drawn.lead} max={365} onChange={(v) => setLead(x.name, "lead", v)} /></td>
                      <td data-label="Work days"><NumberField hideLabel label={`Work days of ${x.name}`} value={x.drawn.work} max={200} onChange={(v) => setLead(x.name, "work", v)} /></td>
                      <td data-label="Last day to start" className={last < project.today ? "bad" : ""}>{show(last)}{last < project.today && ", already past"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <Import project={project} onLoad={(parts, people) => { setJumps(jumps + 1); start("Your sheets are loaded", { ...project, name: "Your project", parts, people }); }} />
      </main>
      <footer>All exhibits, people, prices and dates in the sample are invented. The plan is calculated in this browser.</footer>
    </>
  );
}
