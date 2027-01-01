import { useEffect, useState } from 'react';
import type { Evals, SetSummary, Side } from '../core/view';

const money = (x: number) => `$${x.toFixed(3)}`;

export function Compare({ sentence }: { sentence: string }) {
  const [evals, setEvals] = useState<Evals | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    fetch('/api/evals')
      .then((r) => r.json())
      .then(setEvals)
      .catch(() => setFailed(true));
  }, []);
  if (!evals) return <p>{failed ? 'The comparison could not load. Untick and tick the sentence to try again.' : 'Loading the 40 test requests…'}</p>;

  return (
    <section className="compare" aria-label="Comparison">
      <h2>40 test requests, without and with the sentence</h2>
      <p>
        “{sentence}” Each request has its right end state written down as rules on the plan, before any answer was
        recorded. The score looks at the plan after a yes to every proposal, not at what the assistant says.
      </p>
      {evals.sets.map((s) => (
        <Summary key={s.set} s={s} evals={evals} />
      ))}
      <p className="small">
        Cost: ${evals.price.input} per million tokens in and ${evals.price.output} out (a token is a piece of text a model
        counts), the <a href={evals.price.source}>list price</a> of the model used, read {evals.price.read}.
      </p>
    </section>
  );
}

function Summary({ s, evals }: { s: SetSummary; evals: Evals }) {
  const rows = evals.rows.filter((r) => r.set === s.set);
  const name = (id: string) => rows.find((r) => r.id === id)!.ask;
  const list = (ids: string[]) =>
    ids.length ? (
      <ul>
        {ids.map((id) => (
          <li key={id}>{name(id)}</li>
        ))}
      </ul>
    ) : (
      <p>None.</p>
    );
  return (
    <>
      <h3>{s.set === 'build' ? `${s.count} requests used while building` : `${s.count} requests set aside, run once at the end`}</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th />
              <th>Without</th>
              <th>With</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Done right</th>
              <td>{s.without.right}</td>
              <td>{s.with.right}</td>
            </tr>
            <tr>
              <th>Done wrong</th>
              <td>{s.count - s.without.right}</td>
              <td>{s.count - s.with.right}</td>
            </tr>
            <tr>
              <th>Tool calls</th>
              <td>{s.without.toolCalls}</td>
              <td>{s.with.toolCalls}</td>
            </tr>
            <tr>
              <th>Cost per request</th>
              <td>{money(s.without.cost / s.count)}</td>
              <td>{money(s.with.cost / s.count)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="verdict">
        Mended {s.mended.length}, broke {s.broke.length}: {s.verdict}.
      </p>
      <details>
        <summary>Which ones it mended and broke</summary>
        <h4>Mended</h4>
        {list(s.mended)}
        <h4>Broke</h4>
        {list(s.broke)}
      </details>
      <details>
        <summary>All {s.count}, with their steps</summary>
        {rows.map((r) => (
          <details key={r.id} className="case">
            <summary>
              {r.ask}{' '}
              <span>
                without {r.without.right ? 'right' : 'wrong'}, {r.without.toolCalls} calls, {money(r.without.cost)} · with{' '}
                {r.with.right ? 'right' : 'wrong'}, {r.with.toolCalls} calls, {money(r.with.cost)}
              </span>
            </summary>
            <Steps title="Without the sentence" side={r.without} />
            <Steps title="With the sentence" side={r.with} />
          </details>
        ))}
      </details>
    </>
  );
}

function Steps({ title, side }: { title: string; side: Side }) {
  return (
    <div>
      <h4>
        {title}: {side.right ? 'done right' : 'done wrong'}
      </h4>
      {side.failures.map((f) => (
        <p key={f} className="warn">
          {f}
        </p>
      ))}
      <ol>
        {side.steps.map((calls, i) => (
          <li key={i}>
            {calls.map((c, k) => (
              <div key={k}>
                <code>{c.call}</code> {c.result}
              </div>
            ))}
          </li>
        ))}
      </ol>
      {side.proposals.length > 0 && <p>Proposed: {side.proposals.join('; ')}.</p>}
      <p>The assistant said: {side.say}</p>
    </div>
  );
}
