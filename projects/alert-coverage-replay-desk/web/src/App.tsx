import { useEffect, useMemo, useRef, useState } from "react";
import { DayChart } from "./DayChart";
import { OwnLog, Roster } from "./OwnData";
import { applyFix, type Advice, type Fix, type Tried } from "./advise";
import { evidence } from "./evidence";
import { SEVERITIES, clock, covered, type Desk, type Log } from "./model";
import { meets, onTime, replay } from "./replay";
import { WINTER, busier, otherSeason, sampleDesk, sampleLog } from "./sample";
import { load, save } from "./store";
import { costText, count, dayShape, emptyText, evidenceText, fixText, lateText, local, note, share, span, worstHole } from "./words";

interface WhatIf { clocks: boolean; busy: boolean; leaves: boolean }
const NONE: WhatIf = { clocks: false, busy: false, leaves: false };
const same = (a: Fix, b: Fix) => JSON.stringify(a) === JSON.stringify(b);

function useAdvice(desk: Desk, log: Log, seen: Log) {
  const [state, setState] = useState<{ desk: Desk; log: Log; advice: Advice | "failed" } | null>(null);
  const id = useRef(0);
  useEffect(() => {
    const mine = ++id.current;
    // A fresh worker for each question, so that an outdated search stops at once.
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    w.onmessage = (e) => { if (e.data.id === mine) setState({ desk, log, advice: e.data.advice }); };
    w.onerror = () => { if (id.current === mine) setState({ desk, log, advice: "failed" }); };
    w.postMessage({ id: mine, desk, log, seen });
    return () => w.terminate();
  }, [desk, log, seen]);
  return state && state.desk === desk && state.log === log ? state.advice : null;
}

export function App() {
  const [{ desk: base, fixes }, setRoster] = useState(load);
  const [log, setLog] = useState(sampleLog);
  const [own, setOwn] = useState(false);
  const [whatIf, setWhatIf] = useState(NONE);
  const [weekend, setWeekend] = useState<boolean | null>(null);
  const [showNote, setShowNote] = useState(false);
  const [copied, setCopied] = useState("");
  const [form, setForm] = useState(0);
  useEffect(() => save(base, fixes), [base, fixes]);

  const proof = useMemo(() => evidence(log, base.missLimit), [log, base.missLimit]);
  const people = base.shifts.reduce((a, b) => (b.weekday > a.weekday ? b : a));
  const desk = useMemo(() => {
    const d = fixes.reduce(applyFix, base);
    const allowed = new Set(proof.filter((e) => e.allowed).map((e) => e.rule));
    return {
      ...d,
      agentRules: d.agentRules.filter((r) => allowed.has(r)),
      clocks: whatIf.clocks ? otherSeason(base) : base.clocks,
      shifts: whatIf.leaves ? d.shifts.map((s) => (s.id === people.id ? { ...s, weekday: Math.max(0, s.weekday - 1) } : s)) : d.shifts,
    };
  }, [base, fixes, proof, whatIf.clocks, whatIf.leaves, people.id]);
  const played = useMemo(() => (whatIf.busy ? busier(log) : log), [log, whatIf.busy]);

  const r = useMemo(() => replay(desk, played), [desk, played]);
  const ok = meets(r, desk);
  const hole = useMemo(() => worstHole(r, desk, played), [r, desk, played]);
  const showWeekend = weekend ?? hole?.weekend ?? false;
  const slots = useMemo(() => dayShape(r, desk, played, showWeekend), [r, desk, played, showWeekend]);
  const advice = useAdvice(desk, played, log);
  const lateAll = SEVERITIES.reduce((n, s) => n + r.late[s], 0);
  const serious = r.late.critical + r.late.high;
  const total = 1 - lateAll / Math.max(1, r.byPeople);

  const add = (more: Fix[]) => {
    const next = [...fixes, ...more.filter((f) => f.kind === "hire" || !fixes.some((g) => same(f, g)))];
    setRoster({ desk: base, fixes: next });
  };
  const undo = (i: number) => {
    const next = fixes.filter((_, j) => j !== i);
    // Without the shift change, a meeting moved along with it could fall outside working hours.
    const d = next.reduce(applyFix, base);
    setRoster({ desk: base, fixes: next.filter((f) => f.kind !== "work" || covered(d, d.work.find((w) => w.id === f.id)!)) });
  };
  const reset = () => { setRoster({ desk: sampleDesk(), fixes: [] }); setLog(sampleLog()); setOwn(false); setWhatIf(NONE); setWeekend(null); setShowNote(false); setForm(form + 1); };
  const clocksLabel = otherSeason(base) === WINTER ? "US clocks go back" : "US clocks go forward";
  const made = fixes.map((f, i) => fixText(fixes.slice(0, i).reduce(applyFix, base), f));
  const plan = advice && advice !== "failed" ? advice : null;
  const assumes = [
    ...(own ? [] : ["Invented sample alerts"]),
    ...(whatIf.clocks ? [clocksLabel] : []), ...(whatIf.busy ? ["Half again as many alerts"] : []), ...(whatIf.leaves ? [`One analyst leaves ${people.name}`] : []),
    ...made.map((m) => `Change made: ${m}`),
  ];
  const text = showNote && plan ? note(desk, r, played, hole, plan.plan, plan.people, proof, ok, assumes) : "";
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); } catch { setCopied("The browser blocked copying. Select the text instead."); }
  };

  const Plan = ({ t, title, button }: { t: Tried; title: string; button: string }) => (
    <div className={`fix ${t.meets ? "good" : ""}`}>
      <h3>{title}</h3>
      <ol>{t.fixes.map((f, i) => <li key={i}>{fixText(desk, f)}</li>)}</ol>
      <p>Late after that: <b>{lateText(t.late)}</b>. {costText(t.cost)}. {t.meets ? "Every target is met." : "The targets are still missed."}</p>
      {t.missed > r.missed && <p className="warn">⚠ In this log the agent would have closed {count(t.missed - r.missed, "real alert")}. An analyst checks only one closed alert in {desk.sample}.</p>}
      {t.empty > 0 && <p className="warn">⚠ With it, {emptyText(t.empty, played)}.</p>}
      <button className="main" onClick={() => add(t.fixes)}>{button}</button>
    </div>
  );

  return (
    <main>
      <header>
        <h1>Where round-the-clock alert coverage breaks</h1>
        <p className="lead">For a director of security operations with analysts in several countries. It replays {own ? "your" : "four weeks of"} alerts against the roster, shows
          when serious alerts wait too long, and finds the cheapest safe change.{!own && " The company, its people and the alerts are invented."}
          {plan?.plan && !fixes.length && <> <b>Start with "Apply this plan", then try a "What if".</b></>}</p>
      </header>

      <section className={`verdict ${ok ? "ok" : ""}`} aria-live="polite">
        <div><span className="big">{r.late.critical} of {r.count.critical} critical alerts late</span>
          <span>{r.late.critical ? `Nobody opened ${r.late.critical === 1 ? "it" : "them"} within` : "All were opened within"} {span(desk.limits.critical)}. {share(onTime(r, "critical"))} were on time; the target is {share(desk.target.critical)}.</span></div>
        <div><span className="big">{share(total)} of all alerts on time</span><span>{ok ? "Every target is met." : total < 0.9 ? "There is more work than the analysts have hours for." : hole ? "The total can look fine while serious alerts wait at one time of day." : "See the table for the targets that are missed."}</span></div>
        <div><span className="big">{hole ? `${clock(hole.from)} to ${clock(hole.to)} UTC` : serious ? "No single worst time" : "No bad hours"}</span>
          <span>{hole ? <>The worst time, {hole.weekend ? "on weekends" : "Monday to Friday"}: {local(desk, hole.site, hole.from)} to {local(desk, hole.site, hole.to)} in {hole.site}. {hole.all === 1 ? "The only late critical or high alert came then." : `It holds ${hole.late} of the ${hole.all} late critical and high alerts.`}</> : serious ? `The ${count(serious, "late critical or high alert")} came at different times of day.` : "No critical or high alert waited too long."}</span>
          <a className="jump" href="#change">Go to what to change</a></div>
      </section>

      <section>
        <div className="buttons whatif"><b>What if</b>
          <button aria-pressed={whatIf.clocks} onClick={() => setWhatIf({ ...whatIf, clocks: !whatIf.clocks })}>{clocksLabel}</button>
          <button aria-pressed={whatIf.busy} onClick={() => setWhatIf({ ...whatIf, busy: !whatIf.busy })}>Half again as many alerts</button>
          <button aria-pressed={whatIf.leaves} onClick={() => setWhatIf({ ...whatIf, leaves: !whatIf.leaves })}>One analyst leaves {people.name}</button>
          <button className="reset" onClick={reset}>Reset sample data</button>
        </div>
        {whatIf.clocks && <p className="foot">Shifts keep their local times. Only sites that change their clocks move against UTC.</p>}
        {whatIf.busy && <p className="foot">Each second alert of the log comes a second time, 40 minutes later.</p>}
        {fixes.length > 0 && <div className="made"><b>Changes made:</b><ul>{made.map((m, i) => (
          <li key={i}>{m} <button className="small" onClick={() => undo(i)}>Undo</button></li>))}</ul></div>}
      </section>

      <div className="two">
        <section>
          <div className="planhead"><h2>One day across the sites</h2>
            <span className="buttons" role="group" aria-label="Days shown">
              <button className="small" aria-pressed={!showWeekend} onClick={() => setWeekend(false)}>Monday to Friday</button>
              <button className="small" aria-pressed={showWeekend} onClick={() => setWeekend(true)}>Weekend</button>
            </span></div>
          <DayChart desk={desk} slots={slots} weekend={showWeekend} hole={hole} />
          {hole && <><h3>What happens from {clock(hole.from)} to {clock(hole.to)} UTC</h3><ul className="plain">{hole.causes.map((c) => <li key={c}>{c}</li>)}</ul></>}
        </section>
        <section id="change" aria-live="polite">
          <h2>What to change</h2>
          {!advice && <p>Replaying the log for each possible change…</p>}
          {advice === "failed" && <p>The search could not run in this browser. The replay above still works.</p>}
          {plan && ok && (r.empty ? <p className="warn">⚠ Every target is met in this replay, but {emptyText(r.empty, played)}.</p> : <p>Every target is met in this replay, and somebody is always on the queue. No change is needed.</p>)}
          {plan && !ok && !plan.plan && <p>No change that was tried helps. The targets, the hours or the budget have to move.</p>}
          {plan?.plan && <Plan t={plan.plan} title={plan.plan.meets ? "Cheapest way to meet the targets" : "Closest to the targets"} button="Apply this plan" />}
          {plan?.people && <Plan t={plan.people} title="Without handing more to the agent" button="Apply this instead" />}
          {plan && <p className="foot">{plan.tried.toLocaleString("en-US")} rosters were replayed: each change alone, then the useful ones in twos, then a third on the best pairs. A better mix of more changes may exist.</p>}
          <table className="levels"><thead><tr><th>Severity</th><th>Open within</th><th className="num">Late</th><th className="num">On time</th><th className="num">Target</th></tr></thead>
            <tbody>{SEVERITIES.map((s) => <tr key={s} className={onTime(r, s) >= desk.target[s] ? "" : "miss"}><th scope="row">{onTime(r, s) >= desk.target[s] ? "✓" : "⚠"} {s[0].toUpperCase() + s.slice(1)}</th>
              <td>{span(desk.limits[s])}</td><td className="num">{r.late[s].toLocaleString("en-US")} of {r.count[s].toLocaleString("en-US")}</td><td className="num">{share(onTime(r, s))}</td><td className="num">{share(desk.target[s])}</td></tr>)}</tbody></table>
        </section>
      </div>

      {plan && plan.singles.length > 0 && (
        <section>
          <h2>Each change on its own</h2>
          <table className="cards"><thead><tr><th>Change</th><th className="num">Critical late</th><th className="num">High late</th><th className="num">Medium and low late</th><th className="num">Cost</th><th className="num">Real alerts the agent closes</th><th /></tr></thead>
            <tbody>{plan.singles.slice(0, 8).map((s) => (
              <tr key={JSON.stringify(s.fix)}><th scope="row">{fixText(desk, s.fix)}</th>
                <td className="num" data-label="Critical late">{r.late.critical} → {s.late.critical}</td><td className="num" data-label="High late">{r.late.high} → {s.late.high}</td>
                <td className="num" data-label="Medium and low late">{(r.late.medium + r.late.low).toLocaleString("en-US")} → {(s.late.medium + s.late.low).toLocaleString("en-US")}</td>
                <td className="num" data-label="Cost">{costText(s.cost)}</td><td className="num" data-label="Real alerts the agent closes">{s.missed}</td>
                <td><button className="small" onClick={() => add([s.fix])}>Apply</button></td></tr>))}</tbody></table>
        </section>
      )}

      <section>
        <h2>What the agent may close</h2>
        <p>The agent looked at each alert and changed nothing. Here its "harmless" verdicts are held against what the analysts found.</p>
        <table className="cards"><thead><tr><th>Alert rule</th><th className="num">Analyst hours</th><th>Evidence</th><th>Decision</th></tr></thead>
          <tbody>{proof.map((e) => {
            const on = desk.agentRules.includes(e.rule);
            return (
              <tr key={e.rule}><th scope="row">{e.rule}</th><td className="num" data-label="Analyst hours">{Math.round(e.minutes / 60)}</td>
                <td>{evidenceText(e, desk.missLimit)}</td>
                <td>{e.allowed ? (on ? <button className="small" onClick={() => {
                  setRoster({ desk: { ...base, agentRules: base.agentRules.filter((x) => x !== e.rule) }, fixes: fixes.filter((f) => f.kind !== "agent" || f.rule !== e.rule) });
                }}>Take back from the agent</button> : <button className="small" onClick={() => add([{ kind: "agent", rule: e.rule }])}>Let the agent close it</button>) : <span className="no">✕ Stays with analysts</span>}</td></tr>);
          })}</tbody></table>
        {r.closed > 0 && <p>In this replay the agent closes {count(r.closed, "alert")}. {r.missed > 0 ? <b className="warn">⚠ {count(r.missed, "of them was", "of them were")} real.</b> : "None of them was real."}</p>}
      </section>

      <section>
        <button className="main" disabled={!plan} onClick={() => { setShowNote(!showNote); setCopied(""); }}>{showNote ? "Close the note" : "Write the note for leadership"}</button>
        {showNote && plan && <div className="note"><pre>{text}</pre><div className="buttons"><button onClick={copy}>Copy the note</button><span role="status">{copied}</span></div></div>}
      </section>

      <section>
        <details><summary><h2>Change the roster and the targets</h2></summary><Roster key={form} desk={base} onUse={(d) => { setRoster({ desk: d, fixes: [] }); window.scrollTo({ top: 0 }); }} /></details>
        <details><summary><h2>Use your own alert log</h2></summary><OwnLog log={log} onUse={(l) => {
          setLog(l); setOwn(true); setWhatIf(NONE); setWeekend(null); setRoster({ desk: { ...base, clocks: l.start }, fixes: [] }); window.scrollTo({ top: 0 }); }} /></details>
        <p className="foot">The replay runs in your browser. The server gets neither your roster nor your log. No AI model is called: the agent's verdicts are part of the log.</p>
      </section>
    </main>
  );
}
