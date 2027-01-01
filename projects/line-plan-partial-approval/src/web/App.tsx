import { useEffect, useState } from 'react';
import { TASKS } from '../core/tasks';
import type { Figures } from '../core/types';
import { READY, type State } from '../core/view';
import { Compare } from './Compare';
import { Plan } from './Plan';

const SENTENCE = 'Before you change a fabric, look up every other item made from it.';

export type Send = (path: string, body: object) => Promise<boolean>;

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
const shortList = (f: Figures) =>
  f.short.length ? f.short.map((s) => `${s.fabric} (${s.yards.toLocaleString('en-US')} yards)`).join(', ') : 'none';

const TOUR = [
  'Choose the linen shirts request, then press "Ask the assistant". Nothing in the plan moves yet.',
  'The three changes only work together. Press the yes button on one card to take all three.',
  'Open "Record and undo" below the changes, then press "Undo this request".',
  'Tick the sentence under the request to compare 40 test requests with and without it.',
];

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [task, setTask] = useState(READY[0]!);
  const [sentence, setSentence] = useState(false);
  const [compare, setCompare] = useState(false);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [tour, setTour] = useState<number | null>(null);

  useEffect(() => {
    fetch('/api/state')
      .then((r) => r.json())
      .then((s: State) => {
        setState(s);
        if (s.request) {
          setSentence(s.request.withSentence);
          setTask(TASKS.find((t) => t.ask === s.request!.text)?.id ?? READY[0]!);
        }
      })
      .catch(() => setMessage('The page could not load the plan. Reload to try again.'));
  }, []);

  const send: Send = async (path, body) => {
    setBusy(true);
    try {
      const r = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
      const answer = await r.json();
      if (answer.state) setState(answer.state);
      setMessage(r.ok ? '' : answer.error);
      return r.ok;
    } catch {
      setMessage('The server did not answer. Try again.');
      return false;
    } finally {
      setBusy(false);
    }
  };

  const ask = (withSentence = sentence) => send('/api/ask', { request: task, withSentence });

  const toggle = (on: boolean) => {
    setSentence(on);
    setCompare(true);
    if (state?.request) void ask(on);
  };

  const reset = async () => {
    await send('/api/reset', {});
    setTask(READY[0]!);
    setSentence(false);
    setCompare(false);
    setTour(null);
  };

  const req = state?.request;
  const taken = req?.changes.filter((c) => c.state === 'yes').length ?? 0;

  return (
    <main>
      <header>
        <h1>The assistant wants to change your spring season. Which changes?</h1>
        <p>
          A clothing brand’s <strong>line plan</strong> lists everything it will sell in a season: price, cost, fabric,
          delivery month and pieces to make. <strong>In:</strong> 24 items and one request. <strong>Out:</strong> proposed
          changes, each with a yes and a no.
        </p>
      </header>

      <section className="ask" aria-label="Request">
        <label htmlFor="request">Request</label>
        <select id="request" value={task} onChange={(e) => setTask(e.target.value)}>
          {READY.map((id) => (
            <option key={id} value={id}>
              {TASKS.find((t) => t.id === id)!.ask}
            </option>
          ))}
        </select>
        <p className="chosen">{TASKS.find((t) => t.id === task)!.ask}</p>
        <button className="primary" disabled={busy || !state} onClick={() => void ask()}>
          Ask the assistant
        </button>
        <label className="check">
          <input type="checkbox" checked={sentence} disabled={busy} onChange={(e) => toggle(e.target.checked)} />
          <span>
            Add to its instructions: “{SENTENCE}”
          </span>
        </label>
        {state && !state.sample && <p className="warn">The plan has changes. Asking again starts from the sample plan.</p>}
        <p className="small">
          Made-up brand, items, prices and people. Recorded answers of a Claude model; its tools run against the plan each
          time.{' '}
          <button className="link" onClick={() => setTour(0)}>
            Show me how
          </button>{' '}
          <button className="link" disabled={busy} onClick={() => void reset()}>
            Reset sample data
          </button>
        </p>
      </section>

      {tour !== null && (
        <aside className="tour" aria-live="polite">
          <p>
            <strong>
              Step {tour + 1} of {TOUR.length}.
            </strong>{' '}
            {TOUR[tour]}
          </p>
          <button onClick={() => setTour(tour + 1 < TOUR.length ? tour + 1 : null)}>
            {tour + 1 < TOUR.length ? 'Next' : 'Close'}
          </button>
        </aside>
      )}

      {message && (
        <p className="error" role="alert">
          {message}
        </p>
      )}

      {state && (
        <>
          <section aria-label="Season figures">
            <table className="figures">
              <thead>
                <tr>
                  <th>The season</th>
                  <th>Before the request</th>
                  <th>With what you took ({taken})</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th>
                    Markup <small>share of sales left after cost</small>
                  </th>
                  <td>{pct(state.sampleFigures.markup)}</td>
                  <td className="now">{pct(state.figures.markup)}</td>
                </tr>
                <tr>
                  <th>Items under $50</th>
                  <td>{state.sampleFigures.under50}</td>
                  <td className="now">
                    {state.figures.under50}
                    {state.figures.groupsWithoutUnder50.length > 0 &&
                      ` (none in ${state.figures.groupsWithoutUnder50.join(', ')})`}
                  </td>
                </tr>
                <tr>
                  <th>
                    Fabrics below the smallest order <small>a mill weaves no less than {state.mill.toLocaleString('en-US')} yards (made up)</small>
                  </th>
                  <td>{shortList(state.sampleFigures)}</td>
                  <td className="now">{shortList(state.figures)}</td>
                </tr>
              </tbody>
            </table>
          </section>

          {req && (
            <section aria-label="Proposed changes">
              <div className="row">
                <h2>
                  {req.changes.length
                    ? `${req.changes.length} proposed ${req.changes.length === 1 ? 'change' : 'changes'}`
                    : 'Nothing was changed'}
                </h2>
                <label className="who">
                  Saying yes as{' '}
                  <select value={state.role} disabled={busy} onChange={(e) => void send('/api/role', { role: e.target.value })}>
                    <option value="merchandiser">Merchandiser (all changes)</option>
                    <option value="pricing">Pricing lead (prices only)</option>
                  </select>
                </label>
              </div>
              <blockquote>
                <span>The assistant says:</span> {req.say}
              </blockquote>
              <ol className="changes">
                {req.changes.map((c) => {
                  const answer = (a: 'yes' | 'no') =>
                    send('/api/decide', {
                      request: req.id,
                      change: c.id,
                      answer: a,
                      versions: Object.fromEntries(state.items.map((i) => [i.n, i.version])),
                    });
                  const open = c.state === 'ok' || c.state === 'needs' || c.state === 'blocked';
                  return (
                    <li key={c.id} className={c.state}>
                      <h3>
                        Item {c.item} · {c.name}
                      </h3>
                      <p className="delta">
                        {c.field}: <s>{c.from}</s> → <strong>{c.to}</strong>
                      </p>
                      <p>{c.reason}</p>
                      {c.then && (
                        <p className="effect">
                          Season{c.with.length ? ' with all of them' : ''}: markup {pct(state.figures.markup)} → {pct(c.then.markup)}, under
                          $50 {state.figures.under50} → {c.then.under50}, fabrics short: {shortList(c.then)}
                          {c.then.groupsWithoutUnder50.length > 0 && `, nothing under $50 in ${c.then.groupsWithoutUnder50.join(', ')}`}
                        </p>
                      )}
                      {c.state === 'needs' && (
                        <p className="warn">
                          Only together with item {c.with.join(' and item ')}. Alone it would break the season.
                        </p>
                      )}
                      {c.state === 'blocked' && <p className="warn">Cannot be taken. {c.why}</p>}
                      {open ? (
                        <p className="buttons">
                          <button disabled={busy || c.state === 'blocked'} onClick={() => void answer('yes')}>
                            {c.state === 'needs' ? `Yes to this and item ${c.with.join(', ')}` : 'Yes'}
                          </button>
                          <button disabled={busy} onClick={() => void answer('no')}>
                            No
                          </button>
                        </p>
                      ) : (
                        <p className="verdict">{c.state === 'yes' ? 'Taken' : c.state === 'no' ? 'Refused' : 'Undone'}</p>
                      )}
                    </li>
                  );
                })}
              </ol>
              <p className="small">
                {req.toolCalls} tool calls, about ${req.cost.toFixed(3)} at the list price shown with the comparison.
              </p>
            </section>
          )}

          {state.record.length > 0 && (
            <details className="record">
              <summary>Record and undo</summary>
              {req && !req.undone && (
                <div className="undo">
                  {state.undo?.back.length ? (
                    <p>Going back would change: {state.undo.back.join('; ')}.</p>
                  ) : (
                    <p>Nothing from this request is in the plan.</p>
                  )}
                  {state.undo?.kept.map((k) => (
                    <p key={k}>Stays: {k}</p>
                  ))}
                  {state.undo?.blocked && <p className="warn">{state.undo.blocked}</p>}
                  <button disabled={busy || !state.undo || !!state.undo.blocked} onClick={() => void send('/api/undo', { request: req.id })}>
                    Undo this request
                  </button>
                </div>
              )}
              <ol>
                {state.record.map((l) => (
                  <li key={l.seq}>
                    <strong>{l.who}</strong> {l.text}
                  </li>
                ))}
              </ol>
            </details>
          )}

          <Plan state={state} busy={busy} send={send} />
        </>
      )}

      {compare && <Compare sentence={SENTENCE} />}
    </main>
  );
}
