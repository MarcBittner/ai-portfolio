import { useState } from "react";
import { Problem } from "./api";
import type { Anchor, Edge, Level, Scenario, Step } from "./types";
import { newStep } from "./view";

const ANCHORS: [Anchor, string][] = [["open", "opening"], ["close", "closing"], ["truck", "the truck"],
  ["carrier_am", "first carrier"], ["carrier_pm", "last carrier"]];
const PER = { fixed: "", floor_units: "unit on the floor", cartons: "carton", orders: "online order", sold: "unit sold" };

export const numberOf = (text: string) => (text.trim() === "" ? NaN : Number(text));

function EdgeInput({ value, set, label }: { value: Edge; set: (e: Edge) => void; label: string }) {
  return (
    <span className="edge">
      <input type="number" step={15} aria-label={`${label}, minutes from`} value={Number.isNaN(value.minutes) ? "" : value.minutes}
        onChange={(e) => set({ ...value, minutes: numberOf(e.target.value) })} />
      <select aria-label={`${label}, relative to`} value={value.anchor} onChange={(e) => set({ ...value, anchor: e.target.value as Anchor })}>
        {ANCHORS.map(([id, text]) => <option key={id} value={id}>min from {text}</option>)}</select>
    </span>
  );
}

export function RoutineScreen({ scenario, apply }: { scenario: Scenario; apply: (s: Scenario) => Promise<void> }) {
  const [name, setName] = useState(scenario.routine.name);
  const [steps, setSteps] = useState(scenario.routine.steps);
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const change = (id: string, c: Partial<Step>) => setSteps(steps.map((s) => (s.id === id ? { ...s, ...c } : s)));
  const remove = (id: string) => setSteps(steps.filter((s) => s.id !== id).map((s) => (
    { ...s, after: s.after.filter((a) => a !== id), needs: s.needs.filter((a) => a !== id) })));

  const submit = async () => {
    setBusy(true);
    setProblems([]);
    try {
      await apply({ ...scenario, routine: { name, steps } });
    } catch (e) {
      setProblems(e instanceof Problem ? e.lines : [String(e)]);
      setBusy(false);
    }
  };

  return (
    <>
      <h1>The routine every store gets</h1>
      <p className="lead">Change how long a step takes, when it may run or what it waits for. Or add the step head office wants next, and
        see which stores it breaks.</p>
      <label className="limit">Name of the routine<input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></label>
      <div className="scroll"><table className="edit">
        <thead><tr><th>Step</th><th>Work, minutes</th><th>Who</th><th>Handheld</th><th>People, up to</th><th>Not before</th><th>Done by</th>
          <th>Waits for</th><th>Protected</th><th>Keep (1 to 9)</th><th /></tr></thead>
        <tbody>{steps.map((s) => (
          <tr key={s.id}>
            <th><input aria-label="Step name" value={s.name} maxLength={60} onChange={(e) => change(s.id, { name: e.target.value })} /></th>
            <td>{s.driver === "fixed"
              ? <input type="number" min={0} aria-label={`${s.name}, minutes`} value={Number.isNaN(s.fixed_minutes) ? "" : s.fixed_minutes}
                  onChange={(e) => change(s.id, { fixed_minutes: numberOf(e.target.value) })} />
              : <><input type="number" min={0} step={0.01} aria-label={`${s.name}, minutes per ${PER[s.driver]}`}
                  value={Number.isNaN(s.minutes_per_unit) ? "" : s.minutes_per_unit}
                  onChange={(e) => change(s.id, { minutes_per_unit: numberOf(e.target.value) })} />
                <small>per {PER[s.driver]}{s.share < 1 && `, ${Math.round(s.share * 100)}% of them`}</small></>}</td>
            <td><select aria-label={`${s.name}, who`} value={s.who} onChange={(e) => change(s.id, { who: e.target.value as Level })}>
              <option value="associate">anyone</option><option value="trained">trained</option><option value="lead">lead</option></select></td>
            <td><input type="checkbox" aria-label={`${s.name}, needs a handheld`} checked={s.handheld}
              onChange={(e) => change(s.id, { handheld: e.target.checked })} /></td>
            <td><input type="number" min={s.crew_min} max={6} aria-label={`${s.name}, people`} value={Number.isNaN(s.crew_max) ? "" : s.crew_max}
              onChange={(e) => change(s.id, { crew_max: numberOf(e.target.value) })} /></td>
            <td><EdgeInput label={`${s.name}, not before`} value={s.start_from} set={(v) => change(s.id, { start_from: v })} /></td>
            <td><EdgeInput label={`${s.name}, done by`} value={s.finish_by} set={(v) => change(s.id, { finish_by: v })} /></td>
            <td><select aria-label={`${s.name}, waits for`} value={s.after[0] ?? s.needs[0] ?? ""} disabled={s.needs.length > 0}
              onChange={(e) => change(s.id, { after: e.target.value ? [e.target.value] : [] })}>
              <option value="">nothing</option>
              {steps.filter((o) => o.id !== s.id).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></td>
            <td><input type="checkbox" aria-label={`${s.name}, must happen on a bad day`} checked={s.protected}
              onChange={(e) => change(s.id, { protected: e.target.checked })} /></td>
            <td><input type="number" min={1} max={9} aria-label={`${s.name}, how long to keep`} disabled={s.protected}
              value={Number.isNaN(s.keep) ? "" : s.keep} onChange={(e) => change(s.id, { keep: numberOf(e.target.value) })} /></td>
            <td>{s.id !== "count" && <button className="link" onClick={() => remove(s.id)}>Remove</button>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <p className="muted">Minutes below zero mean before that moment. A protected step must fit even when one person is missing or the truck is late. When something has to give, the step with
        the lowest Keep goes first.</p>
      {problems.length > 0 && <div className="alert" role="alert">{problems.map((p) => <p key={p}>{p}</p>)}</div>}
      <div className="actions">
        <button className="main" disabled={busy} onClick={submit}>{busy ? "Checking…" : "Check all stores again"}</button>
        <button disabled={steps.length >= 14} onClick={() => setSteps([...steps, newStep(steps)])}>Add a step</button>
      </div>
    </>
  );
}
