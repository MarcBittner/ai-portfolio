import type { Change, Condition, Rule, State } from "./types";
import { COSTS, newCondition, type Typed } from "./view";

export function RuleEditor({ change, state, onChange }: { change: Change; state: State; onChange: (c: Change) => void }) {
  if (change.kind === "remove") {
    const rule = state.policy.find((r) => r.id === change.rule_id);
    return <section className="panel"><h2>The change</h2><p>Turn off <b>{rule?.name ?? change.rule_id}</b>.</p><p className="muted">{rule?.text}</p></section>;
  }
  const rule = change.rule;
  const set = (patch: Partial<Rule>) => onChange({ kind: "set", rule: { ...rule, ...patch } });
  const setCondition = (i: number, patch: Partial<Condition>) =>
    set({ conditions: rule.conditions.map((c, j) => (j === i ? { ...c, ...patch } : c)) });
  return (
    <section className="panel">
      <h2>The rule</h2>
      <label className="field">Name
        <input value={rule.name} maxLength={60} onChange={(e) => set({ name: e.target.value })} />
      </label>
      <label className="field">Action
        <select value={rule.action} onChange={(e) => set({ action: e.target.value as Rule["action"] })}>
          {Object.entries(state.actions).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>
      <p className="when">When all of these are true</p>
      {rule.conditions.map((c, i) => {
        const kind = state.signals[c.signal].kind;
        return (
          <div className="condition" key={i}>
            <select aria-label="Signal" value={c.signal}
              onChange={(e) => setCondition(i, newCondition(e.target.value, state.signals, state.partners))}>
              {Object.entries(state.signals).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
            </select>
            <div className="row">
              {kind === "number" && <>
                <select aria-label="Comparison" value={c.op} onChange={(e) => setCondition(i, { op: e.target.value as Condition["op"] })}>
                  <option value=">=">at least</option><option value="<=">at most</option>
                </select>
                <input aria-label="Value" inputMode="decimal" className="short" value={String(c.value)}
                  onChange={(e) => setCondition(i, { value: e.target.value })} />
              </>}
              {kind === "flag" &&
                <select aria-label="Value" value={String(c.value)} onChange={(e) => setCondition(i, { value: e.target.value === "true" })}>
                  <option value="true">yes</option><option value="false">no</option>
                </select>}
              {kind === "text" && <input aria-label="Value" value={String(c.value)} maxLength={24} onChange={(e) => setCondition(i, { value: e.target.value })} />}
              {rule.conditions.length > 1 &&
                <button className="link" onClick={() => set({ conditions: rule.conditions.filter((_, j) => j !== i) })}>Remove</button>}
            </div>
          </div>
        );
      })}
      {rule.conditions.length < 5 &&
        <button className="quiet" onClick={() => set({ conditions: [...rule.conditions, newCondition("account_age_days", state.signals, state.partners)] })}>Add a condition</button>}
    </section>
  );
}

export function Costs({ costs, labels, onChange, onDefaults }: { costs: Typed; labels: State["labels"]; onChange: (t: Typed) => void; onDefaults: () => void }) {
  return (
    <section className="panel">
      <h2>Your costs and limits</h2>
      <p className="muted">The starting numbers are invented. Put in your own.</p>
      {COSTS.map((c) => (
        <label className="cost" key={c.key}><span>{labels[c.key]}</span>
          <input type="number" step={c.step} min={0} value={costs[c.key]} onChange={(e) => onChange({ ...costs, [c.key]: e.target.value })} />
        </label>
      ))}
      <button className="link" onClick={onDefaults}>Back to the starting numbers</button>
    </section>
  );
}
