'use client';

import { useEffect, useRef, useState } from 'react';
import { Checks } from '../components/Checks';
import { CodePanel } from '../components/CodePanel';
import { Decision } from '../components/Decision';
import { Evidence } from '../components/Evidence';
import { Prices } from '../components/Prices';
import { Rules } from '../components/Rules';
import { PAGE } from '../bench/sample';
import { findingKeys, useBench } from './useBench';

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`;

export default function Home() {
  const bench = useBench();
  const { judged, round, busy, error, hasModel } = bench;
  const [picked, setPicked] = useState(0);
  const [file, setFile] = useState(PAGE);
  const code = useRef<HTMLElement>(null);
  useEffect(() => setPicked(0), [round, judged?.findings.length]);

  const openFile = (path: string) => {
    setFile(path);
    code.current?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };
  const failing = judged ? judged.total - judged.passed : 0;
  const finding = judged?.findings[picked] ?? judged?.findings[0];
  const headline = !judged ? 'An agent says this change is done. Is it?'
    : judged.status === 'broken' ? `Round ${round.n} does not run`
      : judged.status === 'send-back' ? `Do not merge round ${round.n}`
        : judged.status === 'ask-client' ? `Round ${round.n} works. Ask the client one thing before you merge`
          : `Round ${round.n} can be merged`;

  return (
    <>
      <header className="top">
        <strong>Agent change replay bench</strong>
        <span>The change: contract prices on a trade shop’s product page. Next.js, GraphQL, PHP, SQL.</span>
        <button type="button" onClick={bench.reset}>Reset sample data</button>
      </header>
      <main>
        <section className={`verdict ${judged?.status ?? 'waiting'}`} aria-busy={busy !== null}>
          <div>
            <h1>{headline}</h1>
            {judged && judged.status !== 'broken' && (
              <p className="score">
                <span className={judged.agentTests.passed === judged.agentTests.total ? 'good' : 'bad'}>Tests the agent wrote: {judged.agentTests.passed} of {judged.agentTests.total} pass</span>
                <span className={failing ? 'bad' : 'good'}>Checks from the client’s price rule: {failing ? `${failing} of ${judged.total} fail` : `all ${judged.total} pass`}</span>
              </p>
            )}
            {!judged && <p className="score">Its own 5 tests pass. This page replays the change against the price rule the client agreed to.</p>}
            <p className="status" role="status">{busy ?? ''}</p>
            {error && <p className="error" role="alert">{error}</p>}
          </div>
          {judged && (judged.status === 'send-back' || judged.status === 'broken') && (
            <div className="act">
              <button type="button" className="main" disabled={busy !== null} onClick={bench.sendBack}>Send back to the agent</button>
              <small>{hasModel ? 'A language model writes the next round. It counts only if more checks pass.' : 'No model is connected. A recorded reply comes back.'}</small>
            </div>
          )}
        </section>

        <div className="work">
          <aside>
            {judged && judged.findings.length > 0 && (
              <>
                <h2>{plural(judged.findings.length, 'defect')}</h2>
                <ol className="findings">
                  {judged.findings.map((f, i) => (
                    <li key={f.id}>
                      <button type="button" aria-pressed={f === finding} onClick={() => setPicked(i)}>
                        <b>{f.title}</b>
                        <span>{f.file.split('/').pop()}{f.checks.length > 0 && `, ${plural(f.checks.length, 'check')}`}
                          {round.before.length > 0 && !round.before.includes(findingKeys(judged)[i]!) && <em>First seen in this round</em>}
                        </span>
                      </button>
                    </li>
                  ))}
                </ol>
              </>
            )}
            <h2>Rounds</h2>
            <ol className="rounds">
              {bench.rounds.map((r, i) => (
                <li key={r.n} aria-current={i === bench.at ? 'step' : undefined}>
                  <button type="button" disabled={busy !== null} onClick={() => bench.open(i)}><b>Round {r.n}</b> {r.by}{r.result && <span>{r.result}</span>}</button>
                  <p>{r.note}</p>
                </li>
              ))}
            </ol>
          </aside>
          <div className="stage">
            {!judged && <Waiting />}
            {judged?.status === 'broken' && (
              <article className="evidence">
                <h2>{judged.broken!.file} does not load</h2>
                <pre className="message">{judged.broken!.message}</pre>
                <button type="button" onClick={() => openFile(judged.broken!.file)}>Open the file</button>
              </article>
            )}
            {finding && <Evidence finding={finding} openFile={openFile} />}
            {judged && !finding && judged.status !== 'broken' && <Decision bench={bench} judged={judged} />}
          </div>
        </div>

        {judged && <Rules bench={bench} judged={judged} />}
        <section ref={code}><CodePanel bench={bench} file={file} setFile={setFile} /></section>
        <Prices bench={bench} />
        {judged && judged.checks.length > 0 && <Checks judged={judged} />}
      </main>
    </>
  );
}

const Waiting = () => (
  <article className="evidence">
    <h2>What is being checked</h2>
    <p className="why">The agent’s tests open one page at a time on a new server. Buyers do not. Here two buyers follow each other, a price changes between two visits, a contract ends overnight and the pricing database goes down.</p>
    <p className="why">Each time the price on the real page is compared with the agreed rule. When they differ, you see which layer got it wrong.</p>
  </article>
);
