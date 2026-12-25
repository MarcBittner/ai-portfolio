import { useEffect, useState } from "react";
import type { Run } from "./App";
import type { Report, Sample } from "./types";
import { aiAnswer, effectText, headline, longestWait, num, perChange, plural, shown, warnings } from "./view";

/** A number field that keeps what is typed and reports only valid numbers. */
export function NumberField({ value, max, min = 0, label, set }: { value: number; max: number; min?: number; label: string; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  return <input type="number" aria-label={label} min={min} max={max} value={text} onBlur={() => setText(String(value))}
    onChange={(e) => { setText(e.target.value); const n = Number(e.target.value); if (e.target.value.trim() && Number.isInteger(n) && n >= min && n <= max && n !== value) set(n); }} />;
}

export function PlanView({ r, s, run }: { r: Report; s: Sample; run: Run }) {
  const x = shown(r), names = x.areas.map((a) => a.area), options = Object.entries(s.options);
  const bad = warnings(r), over = x.excess > 0 || x.weeks > r.budget;
  const all = (list: string[]) => Object.fromEntries(names.map((a) => [a, list]));
  const toggle = (area: string, o: string) => {
    run((now) => {
      const plan = { ...(now.mine ?? Object.fromEntries(x.areas.map((a) => [a.area, a.bought]))) }, had = plan[area] ?? [];
      plan[area] = had.includes(o) ? had.filter((y) => y !== o) : [...had, o];
      return { mine: plan };
    });
  };
  const preset = (label: string, list: string[]) => <button aria-pressed={!!r.mine && x.areas.every((a) => a.bought.join() === list.join())} onClick={() => run({ mine: all(list) })}>{label}</button>;
  const open = r.defects.filter((d) => !d.cause && d.found_by === "customer").length;
  return (
    <>
      <section className="hero">
        <h1>{headline(r)}</h1>
        <p>For the leader of quality engineering and developer experience: where do the engineer-weeks of next quarter go? The desk replays {r.changes} past changes as if each investment had already been in place.</p>
        {bad.length > 0 && <ul className={over ? "alert" : "calm"}>{bad.map((w) => <li key={w}>{w}</li>)}</ul>}
        {open > 0 && <p><a className={over ? "button main" : "button"} href="#/defects">Give the open defects a cause</a></p>}
      </section>
      <section className="strip">
        <label><span>Engineer-weeks to spend</span><NumberField label="Engineer-weeks to spend" value={r.budget} max={500} set={(budget) => run({ budget })} /></label>
        <label><span>A fitting test catches, of 100</span><NumberField label="A fitting test catches, of 100" value={r.catch} max={100} set={(n) => run({ catch: n })} /></label>
        <div className="presets"><span>Compare plans</span><div className="row">
          <button aria-pressed={!r.mine} onClick={() => run({ mine: null })}>Advised plan</button>
          {preset("Faster pipeline everywhere", ["affected_tests"])}
          {preset("AI review everywhere", ["ai_review"])}
          {preset("Buy nothing", [])}
        </div></div>
      </section>
      <section>
        <h2>What changes in each area</h2>
        <div className="scroll"><table className="cards">
          <thead><tr><th>Area</th><th>Major defects at customers</th><th>Limit</th><th>Hours from review to release, per change</th><th>Longest wait today</th></tr></thead>
          <tbody>{x.areas.map((a) => <tr key={a.area}>
            <td><b>{a.area}</b></td>
            <td data-label="Major defects at customers" className={a.over > 0 ? "red" : ""}>{num(a.now.major)} to {num(a.then.major)}{a.over > 0 ? ", above the limit" : ""}</td>
            <td data-label="Limit"><NumberField label={`Limit for ${a.area}`} value={a.limit} max={1000} set={(n) => run((now) => ({ limits: { ...now.limits, [a.area]: n } }))} /></td>
            <td data-label="Hours from review to release, per change">{num(perChange(a, "now"))} to {num(perChange(a, "then"))}</td><td data-label="Longest wait today">{longestWait(a)}</td></tr>)}</tbody>
        </table></div>
      </section>
      <section>
        <h2>{r.mine ? "Your plan" : "The advised plan"}: {x.weeks} of {r.budget} engineer-weeks</h2>
        <p>Tick a box to change the plan. Next to each box stands what this one investment adds to the rest of the plan. Review and pipeline run side by side, so the shorter wait is worth nothing until the longer one shrinks.</p>
        <div className="scroll"><table className="grid cards">
          <thead><tr><th>Investment</th><th>Weeks per area</th>{names.map((a) => <th key={a}>{a}</th>)}</tr></thead>
          <tbody>{options.map(([o, info]) => <tr key={o}>
            <td><b>{info.name}</b><small>{info.does}</small></td>
            <td data-label="Weeks per area"><NumberField label={`Weeks for ${info.name}`} min={1} max={100} value={r.costs[o]} set={(n) => run((now) => ({ costs: { ...now.costs, [o]: n } }))} /></td>
            {x.areas.map((a) => { const on = a.bought.includes(o), e = r.effects[a.area][o], text = effectText(e); return (
              <td key={a.area} data-label={a.area} className={on ? "on" : ""}><label className="cell"><input type="checkbox" checked={on} aria-label={`${info.name}, ${a.area}`} onChange={() => toggle(a.area, o)} />
                <span className={e.major > 0 ? "red" : text === "no gain" ? "soft" : ""}>{text}</span></label></td>); })}
          </tr>)}</tbody>
        </table></div>
      </section>
      <section>
        <h2>May AI review low-risk changes alone?</h2>
        <p>Answered with the rest of this plan in place, from what people found in review.</p>
        <div className="scroll"><table className="cards">
          <thead><tr><th>Area</th><th>Answer</th><th>Low-risk changes</th><th>Hours saved</th><th>Written by AI</th><th>Defects at customers, AI / people</th></tr></thead>
          <tbody>{r.ai_review.map((a, i) => { const w = r.authors[i]; return <tr key={a.area}>
            <td><b>{a.area}</b></td><td data-label="Answer" className={a.answer === "no" ? "red" : ""}>{aiAnswer(a)}</td><td data-label="Low-risk changes">{a.low_risk} of {a.changes}</td><td data-label="Hours saved">{num(a.hours)}</td>
            <td data-label="Written by AI">{w.ai.changes} of {a.changes}</td><td data-label="Defects at customers, AI / people">{w.ai.escaped} in {w.ai.changes} / {w.person.escaped} in {w.person.changes}</td></tr>; })}</tbody>
        </table></div>
        <p className="soft">The counts of defects at customers are small. They do not show that AI or people write safer code.</p>
      </section>
    </>
  );
}
