import { NumberField } from "./NumberField";
import type { Best, Rule } from "./types";
import { isPreset, plural, PRESETS, shortDay } from "./view";

interface Props {
  rule: Rule; text: string; best: Best | null;
  onChange: (r: Partial<Rule>) => void; onBest: () => void; onUseBest: () => void;
}

export function RulePanel({ rule, text, best, onChange, onBest, onUseBest }: Props) {
  return (
    <section className="rule">
      <h2>The gate rule</h2>
      <div className="row">
        {PRESETS.map((p) => (
          <button key={p.name} className="preset" aria-pressed={isPreset(rule, p.rule)} onClick={() => onChange(p.rule)}>{p.name}</button>
        ))}
        <button onClick={onBest}>Find the best setting</button>
      </div>
      <p className="ruletext">{text}</p>
      <details>
        <summary>Set each part yourself</summary>
        <div className="grid">
          <label className="check"><input type="checkbox" checked={rule.failed} onChange={(e) => onChange({ failed: e.target.checked })} />
            Hold on a red test. Nobody waves it through.</label>
          <label className="check"><input type="checkbox" checked={rule.unproven} onChange={(e) => onChange({ unproven: e.target.checked })} />
            Hold when a flow has no test that passed first time.</label>
          <label>A pass on a rerun{" "}
            <select value={rule.reruns} onChange={(e) => onChange({ reruns: e.target.value as Rule["reruns"] })}>
              <option value="accept">counts as a pass</option>
              <option value="hold">holds the release</option>
              <option value="excuse">holds, unless the test is known to be noisy</option>
            </select></label>
          {rule.reruns === "excuse" && (
            <NumberField label="Noisy from" value={rule.flicker_percent} min={1} max={100}
              unit="% of earlier releases needed a rerun" onChange={(n) => onChange({ flicker_percent: Math.round(n) })} />
          )}
          <label>Look at{" "}
            <select value={rule.scope} onChange={(e) => onChange({ scope: e.target.value as Rule["scope"] })}>
              <option value="changed">flows the release says it changed</option>
              <option value="all">every flow that was tested</option>
            </select></label>
          <NumberField label="Hours one hold costs" value={rule.hold_hours} min={0} max={1000} onChange={(n) => onChange({ hold_hours: n })} />
          <NumberField label="Extra hours a Sev 1 counts for" value={rule.sev1_hours} min={0} max={10000} onChange={(n) => onChange({ sev1_hours: n })} />
        </div>
      </details>
      {best && (
        <div className="best">
          <p><b>Best in hindsight:</b> {best.rule_text} It is on for {plural(best.best.teams_on, "team")}, stops {best.best.stopped} and
            holds {plural(best.best.good_held, "good release")}.{" "}
            <button className="link" onClick={onUseBest}>Use this setting</button></p>
          {best.check && (
            <p><b>Do not trust that number yet.</b> The best setting chosen on the first {plural(best.check.learned_on, "release")} alone, then used
              on the {best.check.checked_on} from {shortDay(best.check.from)}, stops {best.check.stopped} of {best.check.escapes} and
              holds {plural(best.check.good_held, "good release")}.</p>
          )}
        </div>
      )}
    </section>
  );
}
