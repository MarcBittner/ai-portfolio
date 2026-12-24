import { useEffect, useMemo, useRef, useState } from "react";
import { dateOf, finish, read } from "./data";
import { chanceOf, costs, HORIZON, path, percent, RUNS, soloSkills } from "./engine";
import { Editor, Num } from "./Editor";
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
    w.onerror = () => { w.terminate(); if (worker.current === w) worker.current = null; setBusy(false); setFault("The calculation stopped. Press Reset sample data, or reload the page."); };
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
  const broken = got ? got.base.projects.filter((p) => p.promised !== null && !got.now.byProject[p.id]) : [];
  const total = promised.length + broken.length;
  const weakest = got ? [...promised].sort((a, b) => chanceOf(got.now, a.id) - chanceOf(got.now, b.id))[0] : undefined;
  const shown = focus && team?.projects.some((p) => p.id === focus) ? focus : weakest?.id ?? team?.projects[0]?.id ?? "";
  const solo = useMemo(() => (team ? soloSkills(team) : []), [team]);
  const top = got?.options[0], lowest = weakest && got ? chanceOf(got.now, weakest.id) : 1;
  const helps = !!top && (top.safe > safe || (top.safe === safe && top.worst > (broken.length ? 0 : lowest)));
  const note = got && team ? decision(got.base, got, good) : "";

  async function copy() {
    try { await navigator.clipboard.writeText(note); setCopied("Copied."); } catch { setCopied("This browser does not allow copying. Select the text instead."); }
  }

  return (
    <>
      <header><strong>Team promise checker</strong><button onClick={() => { setFocus(null); set({ base: sample, ids: [], good: 0.8 }); }}>Reset sample data</button></header>
      <main>
        <h1>Which promised date will we miss, and what do we change today?</h1>
        <p className="lead">For an engineering manager and a product manager who share one plan: {base.people.length} people, {base.projects.length === 1 ? "one project" : `${base.projects.length} projects`}.
          This page plays the plan {RUNS} times with the slips of past tasks, then tries each change you could make without hiring.</p>
        <p className="lead"><small>The plan starts on {finish(base.today, 1)} {dateOf(base.today, 1).getUTCFullYear()}. The sample team and its data are invented.</small></p>
        {fault && <p className="error" role="alert">{fault}</p>}
        {!got || !team ? !fault && <p>Playing the plan {RUNS} times…</p> : (
          <>
            <section className={`verdict ${safe === total ? "ok" : "bad"}`} aria-live="polite" aria-busy={busy}>
              <h2>{headline(safe, total)}</h2>
              <p>{total === 0 ? "Add one under Promised dates." : <>At risk means a chance below <label className="inline"><Num label="Wanted chance in percent" min={50} max={99} value={Math.round(good * 100)} onValue={(v) => set({ good: Math.round(v) / 100 })} />%</label> to make the date. With {RUNS} runs, a chance is good to about 5 points either way.</>} {busy && <b>Working…</b>}</p>
              {got.labels.length > 0 && <div className="done"><b>Changes so far</b><ol>{got.labels.map((l, i) => <li key={i}>{l}</li>)}</ol></div>}
              {got.dropped.length > 0 && <p>{got.dropped.length === 1 ? "1 earlier change no longer fits the edited plan and was" : `${got.dropped.length} earlier changes no longer fit the edited plan and were`} left out.</p>}
              <div className="row next">{got.options.length > 0 && <button className={ids.length ? "" : "primary"} onClick={() => document.getElementById("changes")?.scrollIntoView({ behavior: "smooth" })}>See what you could change</button>}
                {ids.length > 0 && <button onClick={() => set({ ids: ids.slice(0, -1) })}>Take back the last change</button>}</div>
              {got.now.stuck.length > 0 && <p className="error">No date for: {got.now.stuck.map((s) => team.tasks.find((t) => t.id === s)?.title).join(", ")}. Nobody has the skill or the time, the tasks wait for each other, or the work goes past {HORIZON} working days.</p>}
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
                      <td>{finish(team.today, o.likely)}<small>{o.late >= HORIZON ? "1 in 7 runs: no end date" : `1 in 7 runs: after ${finish(team.today, o.late)}`}</small></td>
                      <td>{why(got.now, team, p.id)} <button className="link" onClick={() => { setFocus(p.id); document.getElementById("weeks")?.scrollIntoView({ behavior: "smooth" }); }}>Show the path</button></td>
                    </tr>);
                })}</tbody>
              </table></div>
              {broken.map((p) => <p key={p.id} className="error">Stopped, so this promise breaks: {p.name}{p.to && `. To be told: ${p.to}`}.</p>)}
            </section>

            <section id="changes">
              <h2>{safe === total ? "Changes that are still open" : "What you could change today"}</h2>
              <p>Each change was played through the same {RUNS} runs. {total > 0 && "Best first: most promises likely to hold, then the best chance for the weakest one."} {total > 0 && !helps && <b>No single change does better than the plan as it is now.</b>}</p>
              <ol className="moves">
                {got.options.slice(0, all ? undefined : 5).map((m) => {
                  const cost = costs(team, got.now, m.forecast);
                  return (
                    <li key={m.id}>
                      <div className="what"><b>{m.label}</b><small>{m.why}</small>
                        <p className={cost.length ? "cost" : "free"}>{cost.length ? `Costs: ${cost.map((c) => `${c.project}: ${c.text}`).join("; ")}.` : "Makes no date clearly worse."}</p></div>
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
              <Grid team={team} slots={got.now.middle} key={shown} path={path(got.now.middle, team.tasks, shown).map((s) => s.task)} />
              {solo.map((s) => <p key={s.skill}><b>Only {s.person} can do {s.skill}.</b> {s.tasks === 1 ? "1 task" : `${s.tasks} tasks`} with {s.days} days of work stop when {s.person} is away.</p>)}
            </section>

            <section>
              <h2>Write it down</h2>
              <p>The text for the team and for whoever was told the dates.</p>
              <pre className="note">{note}</pre>
              <div className="row"><button onClick={copy}>Copy the text</button><span role="status">{copied}</span></div>
            </section>

            <Editor base={base} onChange={(next) => set({ base: next })} onReplace={(next) => { setFocus(null); setGot(null); set({ base: next, ids: [] }); }} />
          </>)}
      </main>
    </>
  );
}

export function headline(safe: number, total: number): string {
  if (total === 0) return "No project has a promised date yet";
  if (total === 1) return safe ? "The promise is likely to hold" : "The promise is at risk";
  return safe === total ? `All ${total} promises are likely to hold` : !safe ? `All ${total} promises are at risk` : `${total - safe} of ${total} promises ${total - safe === 1 ? "is" : "are"} at risk`;
}

export function why(f: Forecast, team: Team, id: string): string {
  const open = team.tasks.find((t) => t.project === id && !t.teach && f.stuck.includes(t.id));
  if (open) return `No end: "${open.title}" cannot be finished in this plan.`;
  const slots = path(f.middle, team.tasks, id);
  if (!slots.length) return "Nothing left to do.";
  // Days on the path when no task ran, because the person for the next one was on leave.
  const gaps = slots.map((s, i) => [s.person, s.start - (slots[i - 1]?.end ?? 0)] as const).filter(([, n]) => n > 0);
  const leave = gaps.reduce((n, g) => n + g[1], 0), who = [...new Set(gaps.map((g) => g[0]))].join(" and ");
  const days = new Map<string, number>();
  for (const s of slots) days.set(s.person, (days.get(s.person) ?? 0) + s.end - s.start);
  const [person, n] = [...days].sort((a, b) => b[1] - a[1])[0];
  const other = slots.filter((s) => s.person === person && team.tasks.find((t) => t.id === s.task)?.project !== id).length;
  return `${person}, for ${n} of the ${slots[slots.length - 1].end} days.${other ? ` ${other === 1 ? "1 of these tasks is" : `${other} of these tasks are`} for other projects.` : ""}${leave ? ` ${leave} more ${leave === 1 ? "day is" : "days are"} leave of ${who}.` : ""}`;
}

export function decision(base: Team, got: Pick<Answer, "team" | "was" | "now" | "labels">, good: number): string {
  const lines = [`Plan of ${finish(base.today, 1)}`, ""];
  lines.push(...(got.labels.length ? ["We change:", ...got.labels.map((l) => `- ${l}`)] : ["We change nothing yet."]), "", "Promises:");
  for (const p of base.projects) {
    if (p.promised === null) continue;
    const o = got.now.byProject[p.id];
    if (!o) { lines.push(`- ${p.name}, ${finish(base.today, p.promised)}: stopped. To be told today: ${p.to || "whoever was told the date"}.`); continue; }
    const c = o.chance ?? 0;
    lines.push(`- ${p.name}, ${finish(base.today, p.promised)}: ${percent(c)} chance${got.labels.length ? ` (was ${percent(got.was.byProject[p.id].chance ?? 0)})` : ""}. ${c >= good ? "We keep the date." : o.offer >= HORIZON ? "No date can be offered as planned." : `Offer ${finish(base.today, o.offer)} instead, or change more.`}`);
  }
  const cost = costs(base, got.was, got.now).filter((c) => !c.text.startsWith("stops,"));
  if (cost.length) lines.push("", "This costs:", ...cost.map((c) => `- ${c.project}: ${c.text}`));
  return lines.join("\n");
}
