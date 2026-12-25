import { useState } from "react";
import type { Plan } from "./engine";
import { fromTables, LIMIT, toTables } from "./tables";

export function Own({ plan, onTake }: { plan: Plan; onTake: (p: Plan) => void }) {
  const [tasks, setTasks] = useState("");
  const [options, setOptions] = useState("");
  const [start, setStart] = useState(plan.start);
  const [say, setSay] = useState<{ ok: boolean; text: string } | null>(null);

  const show = () => {
    const [t, o] = toTables(plan);
    setTasks(t);
    setOptions(o);
    setStart(plan.start);
    setSay({ ok: true, text: "This is the program as it started, without the news and decisions since. Change it here or in a spreadsheet, and paste it back." });
  };
  const take = () => {
    try {
      const p = fromTables(tasks, options, start);
      setSay(null);
      onTake(p);
    } catch (e) {
      setSay({ ok: false, text: e instanceof Error ? e.message : "These tables cannot be read." });
    }
  };

  return (
    <section id="own" className="own">
      <h2>Use your own program</h2>
      <p>
        Two tables, as CSV. The first has one line per piece of work. The last piece of each initiative carries the promised date and what a week of delay costs.
        The second lists the decisions that could help: <b>cut</b> takes days away, <b>help</b> makes the work faster, <b>skip</b> does not wait for an input.
        At most {LIMIT.initiatives} initiatives, {LIMIT.tasks} tasks and {LIMIT.options} decisions.
      </p>
      <div className="actions">
        <button onClick={show}>Show this program as tables</button>
        <label>Plan starts on Monday <input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
      </div>
      <label>Work
        <textarea rows={7} wrap="off" spellCheck={false} value={tasks} onChange={(e) => setTasks(e.target.value)}
          placeholder={"initiative,task,team,days,after,promised,week_costs_k\nNew portal,Security check,Security,9,,,\nNew portal,Launch,Product,2,Security check,2027-01-22,80"} />
      </label>
      <label>Decisions
        <textarea rows={4} wrap="off" spellCheck={false} value={options} onChange={(e) => setOptions(e.target.value)}
          placeholder={"task,action,decision,decider,lead,amount,cost_k\nSecurity check,cut,Check only the login,Head of Security,1,4,5"} />
      </label>
      <button className="main" disabled={!tasks.trim()} onClick={take}>Check and use</button>
      {say && <p role="status" className={say.ok ? "fine" : "late"}>{say.text}</p>}
      <p className="small">The tables stay in this browser. Only the text of an update is sent, when you press Read the update, with the names of the work around it.</p>
    </section>
  );
}
