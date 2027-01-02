import { useEffect, useRef, useState } from 'react';
import { Refused, runAfternoon, sendPlan, type Afternoon, type Plan, type Split } from './api';
import { Compare, Counts, Play, SaleCard } from './parts';

const STEPS = [
  'Press “Run the afternoon”.',
  'Press “Show its last minutes” on the first house.',
  'Choose “1 in 10 houses”, then run the afternoon again.',
  'Press “Send this plan to the sales desk”.',
];

const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function App() {
  const [split, setSplit] = useState<Split>('bidders');
  const [result, setResult] = useState<Afternoon | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState('');
  const [step, setStep] = useState<number | null>(null);
  const top = useRef<HTMLElement>(null);

  const passed = (n: number) => setStep((s) => (s === n ? (n + 1 < STEPS.length ? n + 1 : null) : s));
  const failed = (e: unknown) =>
    setError(e instanceof Refused ? e.message : 'That did not work. Check your connection, then press the same button again.');

  useEffect(() => {
    if (result && !playing) top.current?.scrollIntoView({ block: 'start' });
  }, [result, playing]);

  async function run() {
    setBusy(true);
    setError('');
    try {
      const next = await runAfternoon(split);
      setResult(next);
      setPlan(null);
      setOpen(null);
      setPlaying(next.stoppedAt !== null && !calm());
      passed(0);
      if (split === 'houses') passed(2);
    } catch (e) {
      failed(e);
    }
    setBusy(false);
  }

  async function send() {
    if (!result) return;
    setBusy(true);
    setError('');
    try {
      setPlan(await sendPlan(result.runId));
      passed(3);
    } catch (e) {
      failed(e);
    }
    setBusy(false);
  }

  function reset() {
    setSplit('bidders');
    setResult(null);
    setPlan(null);
    setOpen(null);
    setError('');
    setStep(null);
    setPlaying(false);
    window.scrollTo(0, 0);
  }

  return (
    <main>
      <header>
        <h1>A new release lost bids. Stop it, then put each sale right.</h1>
        <p className="lead">
          For the manager who answers for a software release. In goes one afternoon of online house auctions, with a new version taking a small part
          of the bids. It turns away some bids that came in time. Out comes when it was stopped automatically, and which sales must open again.
        </p>
        <p className="rule">
          Auction rule: a bid in the last 3 minutes gives everybody 3 more minutes. A release is a new version of the software.
        </p>
        <fieldset>
          <legend>Who gets the new version first?</legend>
          {(['bidders', 'houses'] as const).map((s) => (
            <label key={s} className={split === s ? 'on' : ''}>
              <input type="radio" name="split" checked={split === s} onChange={() => setSplit(s)} />1 in 10 {s}
            </label>
          ))}
        </fieldset>
        <div className="row">
          <button type="button" onClick={run} disabled={busy || playing}>
            {busy ? 'Working…' : 'Run the afternoon'}
          </button>
          <button type="button" className="quiet" onClick={() => setStep(0)}>
            4-step tour
          </button>
          <button type="button" className="quiet" onClick={reset}>
            Reset sample data
          </button>
        </div>
        <p className="small">
          Made-up marketplace, houses, bidders, staff and figures. The clock is sped up; both versions of the bid service really run. Fixed rules,
          no AI. Nothing is sent.
        </p>
      </header>

      {step !== null && (
        <div className="tour" role="status">
          <span>
            <b>
              Step {step + 1} of {STEPS.length}.
            </b>{' '}
            {STEPS[step]}
          </span>
          <button type="button" className="quiet" onClick={() => setStep(null)}>
            Close tour
          </button>
        </div>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {playing && result?.stoppedAt != null && <Play until={result.stoppedAt} done={() => setPlaying(false)} />}

      {result && !playing && (
        <section ref={top} className={step === null ? '' : 'toured'} aria-live="polite">
          <p className="small">
            New version first for 1 in 10 {result.split}. {result.houses} houses, {result.bids} bids, 1 PM to 4 PM.
          </p>
          <h2>{result.headline}</h2>
          <p className="held">{result.held}</p>
          <p className="small">{result.after}</p>
          <ul className="sales">
            {result.sales.map((sale) => (
              <SaleCard
                key={sale.house}
                sale={sale}
                open={open === sale.house}
                toggle={() => {
                  setOpen(open === sale.house ? null : sale.house);
                  if (sale.house === result.sales[0]?.house) passed(1);
                }}
              />
            ))}
          </ul>
          <Compare result={result} />
          {result.stoppedAt === null ? (
            <p>Nothing was stopped, so there is no plan to send.</p>
          ) : plan ? (
            <div className="sent">
              <p>
                <b>Sent at {new Date(plan.sentAt).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}, your time.</b> Owner: {plan.owner}.
              </p>
              <p>{plan.note}</p>
              <a className="button" download="release-record.md" href={`data:text/markdown;charset=utf-8,${encodeURIComponent(plan.record)}`}>
                Download the record
              </a>
            </div>
          ) : (
            <button type="button" onClick={send} disabled={busy}>
              Send this plan to the sales desk
            </button>
          )}
        </section>
      )}

      <details>
        <summary>How often is this right?</summary>
        <Counts />
      </details>
      <details>
        <summary>How it works, in the trade’s words</summary>
        <p>
          The new version gets a small share first (a canary release). It takes each bid into a queue and, by mistake, judges it by the time a
          worker picks it up. A watcher judges every answer again from the front door log alone, every 10 seconds; one answer that is surely wrong
          sets the share of the new version to zero, 20 seconds later.
        </p>
        <p>
          Front door machine clocks differ by up to 50 thousandths of a second. A bid within 100 thousandths of the end cannot be settled from the
          log: it stops nothing and goes to a person. Both figures are this demo’s own. Page and server talk GraphQL.
        </p>
      </details>
    </main>
  );
}
