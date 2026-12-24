import { useState } from "react";
import { ask } from "./api";
import { errorsOf, type DeskProps } from "./App";
import type { Absence, Plan } from "./types";
import { isoAfter } from "./view";

/** The sample names whoever is primary at night in week 2, because that is the seat few people can take. */
const sample = (plan: Plan) => {
  const w = Math.min(Math.max(1, plan.lockedWeeks), plan.weeks - 1);
  const name = plan.rota[w].night.primary ?? plan.rota[w].day.primary ?? plan.team[0].name;
  const day = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
  return `Hi, it's ${name.split(" ")[0]}. Family emergency, I have to travel and will be offline ${day(isoAfter(plan.start, 7 * w + 1))} to ${day(isoAfter(plan.start, 7 * w + 4))}. Laptop stays home. Sorry for the short notice.`;
};

export function Absent({ plan, use }: Pick<DeskProps, "plan" | "use">) {
  const [message, setMessage] = useState("");
  const [read, setRead] = useState<Absence | null>(null);
  const [form, setForm] = useState({ name: "", from: "", to: "" });
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const send = async () => {
    setBusy(true); setProblem(""); setRead(null);
    try {
      const a = await ask<Absence>("message", { plan, message });
      setRead(a); setForm({ name: a.name, from: a.from, to: a.to });
    } catch (e) { setProblem(errorsOf(e).join(" ")); } finally { setBusy(false); }
  };
  const ready = form.name && form.from && form.to && form.to >= form.from && plan.team.some((e) => e.name === form.name);
  const mark = () => {
    use({ ...plan, team: plan.team.map((e) => e.name === form.name ? { ...e, away: [...e.away, { from: form.from, to: form.to }] } : e) },
      `${form.name} is marked away from ${form.from} to ${form.to}.`);
    setMessage(""); setRead(null); setForm({ name: "", from: "", to: "" });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <section>
      <h2>Someone just dropped out</h2>
      <div className="split">
        <div>
          <label>Paste their message
            <textarea rows={4} maxLength={2000} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Rohan: I am out 9 to 12 March" />
          </label>
          <div className="row">
            <button disabled={busy || !message.trim()} onClick={send}>{busy ? "Reading…" : "Read the message"}</button>
            <button className="quiet" onClick={() => { setMessage(sample(plan)); setRead(null); setProblem(""); }}>Use a sample message</button>
          </div>
          {problem && <p className="bad-text" role="alert">{problem}</p>}
          {read && (
            <div className="read" role="status">
              <p><strong>Read by: {read.readBy}</strong></p>
              <p>From the message: <q>{read.quote}</q></p>
              <ul>{read.checks.map((c) => <li key={c}>{c}</li>)}</ul>
            </div>
          )}
        </div>
        <div className="fields">
          <label>Engineer
            <select value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })}>
              <option value="">Choose</option>{plan.team.map((e) => <option key={e.name}>{e.name}</option>)}
            </select>
          </label>
          <label>First day away<input type="date" value={form.from} onChange={(e) => setForm({ ...form, from: e.target.value })} /></label>
          <label>Last day away<input type="date" value={form.to} onChange={(e) => setForm({ ...form, to: e.target.value })} /></label>
          <button disabled={!ready} onClick={mark}>Mark as away</button>
        </div>
      </div>
    </section>
  );
}
