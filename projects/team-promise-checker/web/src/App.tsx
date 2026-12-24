import { useEffect, useMemo, useRef, useState } from "react";
import { dateOf, daysUntil, finish, iso, read } from "./data";
import { chanceOf, costs, HORIZON, path, percent, RUNS, soloSkills } from "./engine";
import { Editor } from "./Editor";
import { Grid } from "./Grid";
import { sample } from "./sample";
import type { Forecast, Team } from "./types";
import type { Answer } from "./worker";

const KEY = "team-promise-checker";
type Saved = { base: Team; ids: string[]; good: number };

function stored(): Saved {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "");
    const got = read(JSON.stringify(s.base));
    if ("team" in got && Array.isArray(s.ids) && s.ids.every((x: unknown) => typeof x === "string") && s.good >= 0.5 && s.good <= 0.99) return { base: got.team, ids: s.ids.slice(0, 20), good: s.good };
  } catch { /* Nothing stored, or not ours: start from the sample. */ }
  return { base: sample, ids: [], good: 0.8 };
}

export function App() {
  const [{ base, ids, good }, setState] = useState<Saved>(stored);
  const [got, setGot] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(true);
  const [all, setAll] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const [fault, setFault] = useState("");
  const worker = useRef<Worker | null>(null);
  const n = useRef(0), answered = useRef(0);

  function start() {
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    w.onmessage = (e: MessageEvent<Answer>) => { if (e.data.n === n.current) { answered.current = n.current; setGot(e.data); setBusy(false); setFault(""); } };
    w.onerror = () => { setBusy(false); setFault("The calculation stopped. Press Reset sample data, or undo your last edit."); };
    worker.current = w;
    return w;
  }
  useEffect(() => () => { worker.current?.terminate(); worker.current = null; }, []);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify({ base, ids, good })); } catch { /* Only means a reload starts from the sample. */ }
    setBusy(true); setCopied("");
    const timer = setTimeout(() => {
      // An answer nobody waits for any more is not worth finishing.
      if (n.current !== answered.current) { worker.current?.terminate(); worker.current = null; }
      (worker.current ?? start()).postMessage({ n: ++n.current, base, ids, good });
    }, 60);
    return () => clearTimeout(timer);
  }, [base, ids, good]);

  const set = (s: Partial<Saved>) => setState((old) => ({ ...old, ...s }));
  const team = got?.team;
  const promised = team?.projects.filter((p) => p.promised !== null) ?? [];
  const safe = got ? promised.filter((p) => chanceOf(got.now, p.id) >= good).length : 0;
  const broken = got ? base.projects.filter((p) => p.promised !== null && !got.now.byProject[p.id]) : [];
  const total = promised.length + broken.length;
  const weakest = got ? [...promised].sort((a, b) => chanceOf(got.now, a.id) - chanceOf(got.now, b.id))[0] : undefined;
  const shown = focus && team?.projects.some((p) => p.id === focus) ? focus : weakest?.id ?? team?.projects[0]?.id ?? "";
  const solo = useMemo(() => (team ? soloSkills(team) : []), [team]);
  const note = got && team ? decision(base, got, good) : "";

  async function copy() {
    try { await navigator.clipboard.writeText(note); setCopied("Copied."); } catch { setCopied("This browser does not allow copying. Select the text instead."); }
  }

  return (
    <>
      <header><strong>Team promise checker</strong><button onClick={() => { setFocus(null); set({ base: sample, ids: [], good: 0.8 }); }}>Reset sample data</button></header>
      <main>
        <h1>Which promised date will we miss, and what do we change today?</h1>
        <p className="lead">For an engineering manager and a product manager on Monday morning. {base.people.length} people share the work behind {base.projects.length === 1 ? "one project" : `${base.projects.length} projects`}.
          This page plays the plan {RUNS} times, with the slips of the team's own finished tasks, and tries each change you could make without hiring. The names and data of the sample are invented.</p>
        {fault && <p className="error" role="alert">{fault}</p>}
        {!got || !team ? <p>Playing the plan {RUNS} times…</p> : (
          <>
            <section className={`verdict ${safe === total ? "ok" : "bad"}`} aria-live="polite" aria-busy={busy}>
              <h2>{total === 0 ? "No project has a promised date yet" : safe === total ? (total === 1 ? "The promise is likely to hold" : `All ${total} promises are likely to hold`) : total === 1 ? "The promise will probably break" : `${total - safe} of ${total} promises will probably break`}</h2>
              <p>{total === 0 ? "Add one under Promised dates." : <>Likely means a chance of at least <label className="inline"><input type="number" min={50} max={99} value={Math.round(good * 100)} aria-label="Wanted chance in percent"
                onChange={(e) => { const v = +e.target.value; if (v >= 50 && v <= 99) set({ good: v / 100 }); }} />%</label>.</>} {busy && <b>Working…</b>}</p>
              {ids.length > 0 && <div className="done"><b>Changes so far</b><ol>{got.labels.map((l) => <li key={l}>{l}</li>)}</ol>
                <button onClick={() => set({ ids: ids.slice(0, -1) })}>Take back the last change</button></div>}
              {got.dropped.length > 0 && <p>{got.dropped.length} earlier change no longer fits the edited plan and was left out.</p>}
              {got.now.stuck.length > 0 && <p className="error">No date for: {got.now.stuck.map((s) => team.tasks.find((t) => t.id === s)?.title).join(", ")}. Nobody has the skill or the time, or the tasks wait for each other.</p>}
            </section>

            <section>
              <div className="scroll"><table className="promises">
                <thead><tr><th>Project, most important first</th><th>Promised for</th><th>Chance to make it</th><th>Likely, and in a bad run</th><th>What the end waits for</th></tr></thead>
                <tbody>{team.projects.map((p) => {
                  const o = got.now.byProject[p.id], was = got.was.byProject[p.id];
                  return (
                    <tr key={p.id}>
                      <td><b>{p.name}</b><small>{p.to || "No date promised"}</small></td>
                      <td>{p.promised === null ? "None" : finish(team.today, p.promised)}</td>
                      <td>{o.chance === null ? "" : <><b className={o.chance >= good ? "good" : "low"}>{percent(o.chance)}</b>{ids.length > 0 && was?.chance != null && <small>was {percent(was.chance)}</small>}
                        <span className="bar"><i className={o.chance >= good ? "good" : "low"} style={{ width: percent(o.chance) }} /></span></>}</td>
                      <td>{finish(team.today, o.likely)}<small>1 in 7 runs: after {finish(team.today, o.late)}</small></td>
                      <td>{why(got.now, team, p.id)} <button className="link" onClick={() => { setFocus(p.id); document.getElementById("weeks")?.scrollIntoView({ behavior: "smooth" }); }}>Show the path</button></td>
                    </tr>);
                })}</tbody>
              </table></div>
              {broken.map((p) => <p key={p.id} className="error">Stopped, so this promise breaks: {p.name}, promised to {p.to}.</p>)}
            </section>

            <section id="changes">
              <h2>{safe === total ? "Changes that are still open" : "What you could change today"}</h2>
              <p>Each change was played through the same {RUNS} runs. Best first: most promises that hold, then the best chance for the weakest one.</p>
              <ol className="moves">
                {got.options.slice(0, all ? undefined : 5).map((m) => {
                  const cost = costs(team, got.now, m.forecast);
                  return (
                    <li key={m.id}>
                      <div className="what"><b>{m.label}</b><small>{m.why}</small>
                        <p className={cost.length ? "cost" : "free"}>{cost.length ? `Costs: ${cost.map((c) => `${c.project}: ${c.text}`).join("; ")}.` : "Costs no other date."}</p></div>
                      <ul className="effect">{promised.map((p) => {
                        const a = chanceOf(got.now, p.id), b = m.forecast.byProject[p.id] ? chanceOf(m.forecast, p.id) : 0;
                        return <li key={p.id}><small>{p.name}</small><b className={b >= good ? "good" : "low"}>{percent(a)} → {percent(b)}</b></li>;
                      })}</ul>
                      <button className="primary" disabled={busy || ids.length >= 20} aria-label={`Make this change: ${m.label}`} onClick={() => { set({ ids: [...ids, m.id] }); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Make this change</button>
                    </li>);
                })}
              </ol>
              {got.options.length > 5 && <button onClick={() => setAll(!all)}>{all ? "Show the best 5" : `Show all ${got.options.length} changes`}</button>}
            </section>

            <section id="weeks">
              <h2>Who does what, week by week</h2>
              <p>One run with typical slips. The outlined tasks are the path the end of this project waits for:</p>
              <div className="row" role="group" aria-label="Project">{team.projects.map((p) => <button key={p.id} aria-pressed={p.id === shown} onClick={() => setFocus(p.id)}>{p.name}</button>)}</div>
              <Grid team={team} slots={got.now.middle} path={path(got.now.middle, team.tasks, shown).map((s) => s.task)} />
              {solo.map((s) => <p key={s.skill}><b>Only {s.person} can do {s.skill}.</b> {s.tasks === 1 ? "1 task" : `${s.tasks} tasks`} with {s.days} days of work stop when {s.person} is away.</p>)}
            </section>

            <section>
              <h2>Write it down</h2>
              <p>The text for the team and for whoever was told the dates.</p>
              <pre className="note">{note}</pre>
              <div className="row"><button onClick={copy}>Copy the text</button><span role="status">{copied}</span></div>
            </section>

            <Editor base={base} today={(t) => daysUntil(base.today, t)} date={(d) => iso(dateOf(base.today, d))} onChange={(next) => set({ base: next })} onReplace={(next) => { setFocus(null); set({ base: next, ids: [] }); }} />
          </>)}
      </main>
    </>
  );
}

export function why(f: Forecast, team: Team, id: string): string {
  const slots = path(f.middle, team.tasks, id);
  if (!slots.length) return "Nothing left to do.";
  const days = new Map<string, number>();
  for (const s of slots) days.set(s.person, (days.get(s.person) ?? 0) + s.end - s.start);
  const [person, n] = [...days].sort((a, b) => b[1] - a[1])[0];
  const other = slots.filter((s) => s.person === person && team.tasks.find((t) => t.id === s.task)?.project !== id).length;
  return `${person}, for ${n} of the ${slots[slots.length - 1].end} days${other ? `, ${other === 1 ? "one task" : `${other} tasks`} of that for other projects` : ""}.`;
}

export function decision(base: Team, got: Pick<Answer, "team" | "was" | "now" | "labels">, good: number): string {
  const lines = [`Plan of ${finish(base.today, 1)}`, ""];
  lines.push(...(got.labels.length ? ["We change:", ...got.labels.map((l) => `- ${l}`)] : ["We change nothing yet."]), "", "Promises:");
  for (const p of base.projects) {
    if (p.promised === null) continue;
    const o = got.now.byProject[p.id];
    if (!o) { lines.push(`- ${p.name}, ${finish(base.today, p.promised)}: stopped. Tell ${p.to || "whoever was told the date"} today.`); continue; }
    const c = o.chance ?? 0;
    lines.push(`- ${p.name}, ${finish(base.today, p.promised)}: ${percent(c)} chance${got.labels.length ? ` (was ${percent(got.was.byProject[p.id].chance ?? 0)})` : ""}. ${c >= good ? "We keep the date." : o.late >= HORIZON ? "No date can be offered as planned." : `Offer ${finish(base.today, o.late)} instead, or change more.`}`);
  }
  const cost = costs(base, got.was, got.now).filter((c) => !c.text.startsWith("stops,"));
  if (cost.length) lines.push("", "This costs:", ...cost.map((c) => `- ${c.project}: ${c.text}`));
  return lines.join("\n");
}
