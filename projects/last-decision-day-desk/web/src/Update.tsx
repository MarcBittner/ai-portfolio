import { useState } from "react";
import { chain, dateOf, type Event, indexOf, type Initiative } from "./engine";
import { at, type Picture, plural, type State } from "./view";

interface Item {
  task: string;
  kind: "date" | "days" | "done" | "vague";
  quote: string;
  date: string | null;
  days: number | null;
}
interface Reading {
  items: Item[];
  left_out: string[];
  source: "model" | "rules";
  note: string;
}

interface Props {
  initiative: Initiative;
  state: State;
  now: Picture;
  onNews: (e: Event[]) => void;
  onText: (t: string) => void;
}

export function Update({ initiative, state, now, onNews, onText }: Props) {
  const [text, setText] = useState(initiative.update);
  const [seen, setSeen] = useState(initiative.update);
  const [reading, setReading] = useState<Reading | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (seen !== initiative.update) {
    setSeen(initiative.update);
    setText(initiative.update);
  }

  const read = async () => {
    setBusy(true);
    setError("");
    setReading(null);
    onText(text);
    try {
      // The work this lead can speak about: their own and what their launch waits for.
      const near = new Set([...state.plan.tasks.filter((t) => t.initiative === initiative.id), ...chain(state.plan, state.events, initiative.id)]);
      const r = await fetch("/api/read", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ text, today: dateOf(state.plan.start, state.today), tasks: [...near].map((t) => ({ id: t.id, name: t.name })) }),
      });
      const answer = await r.json().catch(() => null);
      if (!r.ok || !answer) setError(typeof answer?.detail === "string" ? answer.detail : "The update could not be read. Try again in a moment.");
      else setReading(answer);
    } catch {
      setError("The desk does not answer. The plan on this page still works. Try again in a moment.");
    }
    setBusy(false);
  };

  const name = (id: string) => state.plan.tasks.find((t) => t.id === id)!.name;
  const change = (i: Item): { event: Event | null; says: string } => {
    const finish = now.finish.get(i.task)!;
    if (i.kind === "vague") return { event: null, says: `No date in it. Ask ${state.plan.tasks.find((t) => t.id === i.task)!.team} for one.` };
    if (finish < state.today) return { event: null, says: "The plan has this work as done already." };
    if (i.kind === "done") return { event: { kind: "news", task: i.task, day: state.today, add: -999, quote: i.quote }, says: "Done." };
    const to = i.kind === "date" ? indexOf(state.plan.start, i.date!) : finish + i.days!;
    if (to < state.today) return { event: null, says: "This date is in the past. Ask again." };
    const add = to - finish;
    if (add === 0) return { event: null, says: `${at(state, to)}, as the plan has it.` };
    return { event: { kind: "news", task: i.task, day: state.today, add, quote: i.quote }, says: `Done by ${at(state, to)}, ${plural(Math.abs(add), "working day")} ${add > 0 ? "later" : "earlier"} than in the plan.` };
  };
  const changes = (reading?.items ?? []).map((i) => ({ item: i, ...change(i) }));
  const events = changes.flatMap((c) => (c.event ? [c.event] : []));

  return (
    <div className="update">
      <label htmlFor={`u-${initiative.id}`}><h3>This week's update</h3></label>
      <textarea id={`u-${initiative.id}`} rows={6} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); setReading(null); }} />
      <button className="main" disabled={busy || !text.trim()} onClick={read}>{busy ? "Reading" : "Read the update"}</button>
      {error && <p role="alert" className="late">{error}</p>}
      {reading && (
        <div className="reading" role="status">
          <p><b className="source">{reading.source === "model" ? "Model" : "Rules"}</b> {reading.note}</p>
          {changes.length === 0 && <p>No news about dates in it. Name the work and a date, like: Beta with six customers will be ready on 5 February.</p>}
          <ul>
            {changes.map((c) => <li key={c.item.task}><b>{name(c.item.task)}.</b> {c.says} <q>{c.item.quote}</q></li>)}
            {reading.left_out.map((l) => <li key={l} className="late">Not used. {l}</li>)}
          </ul>
          {events.length > 0 && <button className="main" onClick={() => { onNews(events); setReading(null); }}>Take into the plan</button>}
        </div>
      )}
    </div>
  );
}
