import type { Bench } from '../app/useBench';
import { type Judgement, OPTIONS } from '../bench/judge';
import { ALWAYS, RULE_TEXT } from '../bench/notes';
import type { RuleName } from '../bench/rules';

export function Rules({ bench, judged }: { bench: Bench; judged: Judgement }) {
  return (
    <section>
      <h2>What the client agreed to</h2>
      <p>The checks come from these answers, never from the code. Change one and the verdict changes with it.</p>
      <div className="rules">
        {(Object.keys(RULE_TEXT) as RuleName[]).map((rule) => {
          const { question, options } = RULE_TEXT[rule];
          return (
            <fieldset key={rule} disabled={bench.busy !== null}>
              <legend>{question}</legend>
              {[...OPTIONS[rule], 'open'].map((value) => (
                <label key={value}>
                  <input type="radio" name={rule} checked={bench.answers[rule] === value} onChange={() => bench.answer(rule, value)} />
                  {value === 'open' ? 'Not agreed yet' : options[value]}
                </label>
              ))}
              {judged.idle.includes(rule) && <small>No price in the tables below depends on this.</small>}
            </fieldset>
          );
        })}
      </div>
      <details>
        <summary>Rules that always hold</summary>
        <ul>{ALWAYS.map((r) => <li key={r}>{r}</li>)}</ul>
      </details>
    </section>
  );
}
