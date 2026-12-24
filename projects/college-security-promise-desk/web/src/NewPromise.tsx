import { type FormEvent, useEffect, useState } from "react";
import { type Answer, type Choices, getAnswer, type Plan, Refused, type Tables, type Wanted } from "./api";
import { withPromise } from "./words";

export function NewPromise({ tables, choices, plan, busy, onAdd }: {
  tables: Tables; choices: Choices; plan: Plan; busy: boolean; onAdd: (next: Tables) => void;
}) {
  const fresh = (): Wanted => ({ college: plan.colleges.at(-1)!, work: "Risk assessment before the audit",
    needs: plan.skills.includes("risk assessment") ? "risk assessment" : plan.skills[0], hours: 16,
    by: new Date(Date.parse(plan.week_starts[1]) + 4 * 86_400_000).toISOString().slice(0, 10) });
  const [wanted, setWanted] = useState(fresh);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [problem, setProblem] = useState("");
  const [working, setWorking] = useState(false);
  useEffect(() => {
    setAnswer(null);
    if (!plan.colleges.includes(wanted.college) || wanted.by < plan.week_starts[0] || wanted.by > plan.last_day) setWanted(fresh());
  }, [plan]);
  const set = (part: Partial<Wanted>) => { setWanted({ ...wanted, ...part }); setAnswer(null); setProblem(""); };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setWorking(true); setProblem(""); setAnswer(null);
    try { setAnswer(await getAnswer(tables, choices, wanted)); } catch (x) { setProblem((x as Refused).message); }
    setWorking(false);
  };
  return (
    <section aria-labelledby="new">
      <h2 id="new">Can we promise this?</h2>
      <p className="lead">Check a request before anyone says yes. No promise already made may get worse for it.</p>
      <form onSubmit={submit}>
        <fieldset disabled={busy || working}>
          <label>College<select value={wanted.college} onChange={(e) => set({ college: e.target.value })}>
            {plan.colleges.map((c) => <option key={c}>{c}</option>)}</select></label>
          <label>Work<input required maxLength={160} value={wanted.work} onChange={(e) => set({ work: e.target.value })} /></label>
          <label>Skill<select value={wanted.needs} onChange={(e) => set({ needs: e.target.value })}>
            {plan.skills.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Hours<input required type="number" min={0.25} max={600} step={0.25} value={Number.isNaN(wanted.hours) ? "" : wanted.hours}
            onChange={(e) => set({ hours: e.target.valueAsNumber })} /></label>
          <label>Wanted by<input required type="date" min={plan.week_starts[0]} max={plan.last_day} value={wanted.by}
            onChange={(e) => set({ by: e.target.value })} /></label>
          <button className="main">{working ? "Checking" : "Check"}</button>
        </fieldset>
      </form>
      {problem && <p className="problem" role="alert">{problem}</p>}
      {answer && (
        <div className={`answer ${answer.verdict}`} role="status">
          <h3>{answer.title}</h3>
          {answer.contract && <p><b>{answer.contract}</b></p>}
          {answer.pushes.length > 0 && <>
            <p>Saying yes to the wanted date would cost:</p>
            <ul>{answer.pushes.map((p) => <li key={p.id}>{p.text}</li>)}</ul>
          </>}
          {answer.date && <>
            <p>{answer.person} would do it.</p>
            <button disabled={busy} onClick={() => onAdd({ ...tables, work: withPromise(tables.work, wanted, answer) })}>Add to the plan</button>
          </>}
        </div>
      )}
    </section>
  );
}
