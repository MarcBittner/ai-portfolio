import { useState } from "react";
import type { State } from "./App";
import { type Firm, type Plan, SKILLS, type Step } from "./engine";
import { MAX_FIRMS, readList, writeList } from "./list";

const num = (v: number): number | string => (Number.isFinite(v) ? v : "");

export function OwnData({ state, onChange }: { state: State; onChange: (next: Partial<State>) => void }) {
  const { plan, order } = state;
  const [firmId, setFirm] = useState(plan.firms[0]?.id ?? "");
  const [text, setText] = useState(() => writeList(plan.firms));
  const [answer, setAnswer] = useState<{ good: boolean; lines: string[] } | null>(null);
  const firm = plan.firms.find((f) => f.id === firmId) ?? plan.firms[0];
  const setPlan = (next: Partial<Plan>) => onChange({ plan: { ...plan, ...next } });
  const edit = (next: Partial<Firm>) => setPlan({ firms: plan.firms.map((f) => (f.id === firm.id ? { ...f, ...next } : f)) });
  const editStep = (id: string, next: Partial<Step>) => setPlan({ steps: plan.steps.map((s) => (s.id === id ? { ...s, ...next } : s)) });
  const hours = (list: number[], k: number, v: number) => list.map((h, i) => (i === k ? v : h));

  const useList = () => {
    const { firms, problems } = readList(text, plan.steps);
    if (problems.length) return setAnswer({ good: false, lines: problems });
    onChange({ plan: { ...plan, firms }, order: firms.map((f) => f.id) });
    setFirm(firms[0].id);
    setAnswer({ good: true, lines: [`The plan now has ${firms.length} ${firms.length === 1 ? "firm" : "firms"}, in the order of the list.`] });
  };
  const add = () => {
    const id = `f${Math.max(0, ...plan.firms.map((f) => Number(f.id.slice(1)))) + 1}`;
    const next: Firm = { id, name: `New firm ${id.slice(1)}`, staff: 40, files: 5000, closes: plan.start, freezeFrom: firm.freezeFrom, freezeTo: firm.freezeTo, connectBy: "", done: [], failsFirst: [] };
    onChange({ plan: { ...plan, firms: [...plan.firms, next] }, order: [...order, id] });
    setFirm(id);
  };
  const remove = () => {
    onChange({ plan: { ...plan, firms: plan.firms.filter((f) => f.id !== firm.id) }, order: order.filter((id) => id !== firm.id) });
    setFirm(plan.firms.find((f) => f.id !== firm.id)!.id);
  };

  return (
    <>
      <section className="panel">
        <h2>Change a firm, or add the next one</h2>
        <div className="row">
          <label>Firm <select value={firm.id} onChange={(e) => setFirm(e.target.value)}>{plan.firms.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
          <button onClick={add} disabled={plan.firms.length >= MAX_FIRMS}>Add a firm</button>
          <button onClick={remove} disabled={plan.firms.length < 2}>Remove this firm</button>
        </div>
        <div className="fields">
          <label>Name<input value={firm.name} maxLength={60} onChange={(e) => edit({ name: e.target.value })} /></label>
          <label>Staff<input type="number" min={1} value={num(firm.staff)} onChange={(e) => edit({ staff: e.target.valueAsNumber })} /></label>
          <label>Client files<input type="number" min={0} value={num(firm.files)} onChange={(e) => edit({ files: e.target.valueAsNumber })} /></label>
          <label>Deal closes<input type="date" value={firm.closes} onChange={(e) => edit({ closes: e.target.value, freezeWas: undefined })} /></label>
          <label>Busy season from<input type="date" value={firm.freezeFrom} onChange={(e) => edit({ freezeFrom: e.target.value, freezeWas: undefined })} /></label>
          <label>Busy season to<input type="date" value={firm.freezeTo} onChange={(e) => edit({ freezeTo: e.target.value })} /></label>
          <label>Connection promised by<input type="date" value={firm.connectBy} onChange={(e) => edit({ connectBy: e.target.value })} /></label>
        </div>
        <fieldset>
          <legend>Already in place</legend>
          {plan.steps.map((s) => <label key={s.id} className="tick"><input type="checkbox" checked={firm.done.includes(s.id)} onChange={(e) => edit({ closing: undefined, done: e.target.checked ? [...firm.done, s.id] : firm.done.filter((d) => d !== s.id), failsFirst: firm.failsFirst.filter((d) => d !== s.id) })} /> {s.name}</label>)}
        </fieldset>
      </section>

      <section className="panel">
        <h2>The team and the steps</h2>
        <div className="fields">
          <label>Plan from the week of<input type="date" value={plan.start} onChange={(e) => setPlan({ start: e.target.value })} /></label>
          {SKILLS.map((s, k) => <label key={s}>{s}, hours a week<input type="number" min={0} value={num(plan.hours[k])} onChange={(e) => setPlan({ hours: hours(plan.hours, k, e.target.valueAsNumber) })} /></label>)}
        </div>
        {plan.extra.some(Boolean) && <p>Extra help in the plan: {SKILLS.map((s, k) => (plan.extra[k] ? `${plan.extra[k]} ${s} hours` : "")).filter(Boolean).join(", ")} a week for the first {plan.extraWeeks} weeks. <button onClick={() => setPlan({ extra: [0, 0, 0], extraWeeks: 0 })}>Remove the extra help</button></p>}
        <div className="scroll" tabIndex={0} role="region" aria-label="Steps, scrolls sideways">
          <table>
            <thead><tr><th>Step</th><th>Skill</th><th>Hours</th><th>+ hours per person</th><th>Part of the floor</th><th>Allowed in busy season</th><th>Needs first</th></tr></thead>
            <tbody>
              {plan.steps.map((s) => (
                <tr key={s.id}>
                  <th scope="row">{s.name}</th>
                  <td>{SKILLS[s.skill]}</td>
                  <td><input aria-label={`Hours for ${s.name}`} type="number" min={0} value={num(s.base)} onChange={(e) => editStep(s.id, { base: e.target.valueAsNumber })} /></td>
                  <td><input aria-label={`Hours per person for ${s.name}`} type="number" min={0} step={0.05} value={num(s.perStaff)} onChange={(e) => editStep(s.id, { perStaff: e.target.valueAsNumber })} /></td>
                  <td><input aria-label={`${s.name} is part of the floor`} type="checkbox" checked={s.floor} onChange={(e) => editStep(s.id, { floor: e.target.checked })} /></td>
                  <td><input aria-label={`${s.name} is allowed in busy season`} type="checkbox" checked={s.inFreeze} onChange={(e) => editStep(s.id, { inFreeze: e.target.checked })} /></td>
                  <td>{s.needs.map((n) => plan.steps.find((x) => x.id === n)!.short).join(", ") || "nothing"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>Paste your own list of firms</h2>
        <p className="soft">One firm a line, from a spreadsheet or as CSV, {MAX_FIRMS} at most. Needed: name, staff, client files, closes. Dates as 2027-02-15 or 2/15/2027, month first. In "done" write any of: {plan.steps.map((s) => s.id).join(", ")}. The list stays in this browser tab.</p>
        <textarea aria-label="List of firms" rows={8} value={text} spellCheck={false} onChange={(e) => setText(e.target.value)} />
        <div className="row">
          <button className="main" onClick={useList}>Use this list</button>
          <button onClick={() => { setText(writeList(plan.firms)); setAnswer(null); }}>Show the current firms</button>
        </div>
        {answer && <div className={`said ${answer.good ? "ok" : "bad"}`} role="status">{answer.lines.slice(0, 8).map((l) => <p key={l}>{l}</p>)}{answer.lines.length > 8 && <p>And {answer.lines.length - 8} more lines with a fault.</p>}</div>}
      </section>
    </>
  );
}
