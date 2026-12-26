import { useState } from "react";
import type { Answer, Event, Sample, State, Week } from "./types";
import { DAYS, same, saysEvent, withEvent } from "./view";

interface Props { state: State; sample: Sample; answer: Answer; change: (s: Partial<State>) => void }

export function Happened({ state, sample, answer, change }: Props) {
  const own = state.week !== null;
  const set = (events: Event[]) => change({ events, steps: [] });
  const on = (list: Event[]) => list.every((e) => state.events.some((x) => same(x, e)));
  const presets = own ? [] : sample.events;
  const others = state.events.filter((e) => !presets.some((p) => on(p.events) && p.events.some((x) => same(x, e))));
  return (
    <section>
      <h2>What happened since Friday?</h2>
      <div className="row">
        {presets.map((p) => (
          <button key={p.id} className="toggle" aria-pressed={on(p.events)}
            onClick={() => set(on(p.events) ? state.events.filter((e) => !p.events.some((x) => same(x, e))) : p.events.reduce(withEvent, state.events))}>
            {p.label}
          </button>
        ))}
        {others.map((e) => (
          <button key={JSON.stringify(e)} className="toggle" aria-pressed="true" onClick={() => set(state.events.filter((x) => x !== e))}>{saysEvent(e)}</button>
        ))}
      </div>
      <Other week={state.week ?? sample.week} add={(e) => set(withEvent(state.events, e))} />
      <label className="slide">
        Hours held back for incidents and tickets: <b>{state.reserve}%</b>{state.steps.some((x) => x.step.type === "reserve") && ` (${answer.week.reserve}% after the step you took)`}
        <input type="range" min={0} max={60} step={5} value={state.reserve} onChange={(e) => change({ reserve: Number(e.target.value), steps: [] })} />
      </label>
    </section>
  );
}

function Other({ week, add }: { week: Week; add: (e: Event) => void }) {
  const [type, setType] = useState<Event["type"]>("away");
  const [who, setWho] = useState("");
  const [day, setDay] = useState("Tue");
  const [hours, setHours] = useState("3");
  const people = week.people.map((p) => p.name);
  const jobs = week.jobs.map((j) => j.id);
  const choices = type === "away" ? people : jobs;
  const chosen = choices.includes(who) ? who : choices[0];
  const h = Number(hours);
  const fine = type !== "failed" || (h > 0 && h <= 12);
  return (
    <details>
      <summary>Something else happened</summary>
      <form className="row" onSubmit={(e) => {
        e.preventDefault();
        if (!fine) return;
        add(type === "away" ? { type, person: chosen, until: day } : type === "failed" ? { type, job: chosen, hours: h } : { type, job: chosen, due: day });
      }}>
        <label>What <select value={type} onChange={(e) => setType(e.target.value as Event["type"])}>
          <option value="away">Somebody is out</option>
          <option value="failed">A job failed on Monday</option>
          <option value="pulled">A directive sets a new date</option>
        </select></label>
        <label>{type === "away" ? "Who" : "Which job"} <select value={chosen} onChange={(e) => setWho(e.target.value)}>{choices.map((c) => <option key={c}>{c}</option>)}</select></label>
        {type === "failed"
          ? <label>Hours to repair <input type="number" min={0.5} max={12} step={0.5} value={hours} onChange={(e) => setHours(e.target.value)} /></label>
          : <label>{type === "away" ? "Out until the end of" : "Due"} <select value={day} onChange={(e) => setDay(e.target.value)}>{DAYS.map((d) => <option key={d}>{d}</option>)}</select></label>}
        <button disabled={!fine}>Add to the week</button>
        {!fine && <span className="hint">Between 0.5 and 12 hours.</span>}
      </form>
    </details>
  );
}
