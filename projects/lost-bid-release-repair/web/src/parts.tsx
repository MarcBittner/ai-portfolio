import { useEffect, useRef, useState } from 'react';
import summary from '../../data/summary.json';
import { clock } from '../../src/core/time.js';
import { START } from '../../src/core/types.js';
import type { Afternoon, Sale } from './api';

const shown = (t: number | null) => (t === null ? 'never stopped' : `stopped at ${clock(t)}`);
const houses = (n: number) => `${n} ${n === 1 ? 'house' : 'houses'}`;

export function Compare({ result }: { result: Afternoon }) {
  const { bidders, houses: byHouse } = summary.afternoons;
  const name = { bidders: 'Split by bidders', houses: 'Split by houses' };
  const of = (x: typeof bidders) =>
    `wrong refusals on ${x.houses.mid} houses (${x.houses.low} to ${x.houses.high}), ${x.reopen.mid} sales to open again (${x.reopen.low} to ${x.reopen.high}), stopped at ${clock(x.stoppedAt.mid)} (${clock(x.stoppedAt.low)} to ${clock(x.stoppedAt.high)})${x.neverStopped ? `, ${x.neverStopped} never stopped` : ''}`;
  const close =
    Math.abs(bidders.houses.mid - byHouse.houses.mid) <= 1 &&
    Math.abs(bidders.reopen.mid - byHouse.reopen.mid) <= 1 &&
    Math.abs(bidders.stoppedAt.mid - byHouse.stoppedAt.mid) < 5 * 60_000;
  return (
    <div className="compare">
      <p>
        <b>This afternoon.</b>{' '}
        {result.compare.map((c) => `${name[c.split]}: wrong refusals on ${houses(c.houses)}, ${shown(c.stoppedAt)}. `)}
      </p>
      <p>
        <b>Over {summary.afternoons.total} made-up afternoons</b>, middle value and range. By bidders: {of(bidders)}. By houses: {of(byHouse)}.{' '}
        {close
          ? 'The runs do not clearly favor either choice.'
          : 'The middle values differ; read them beside the ranges, which overlap.'}
      </p>
    </div>
  );
}

function Timeline({ sale }: { sale: Sale }) {
  const from = Math.min(...sale.timeline.map((p) => p.time));
  const to = Math.max(...sale.timeline.map((p) => p.end), from + 1);
  const x = (t: number) => `${2 + (96 * (t - from)) / (to - from)}%`;
  return (
    <div className="timeline">
      <p className="legend">Time runs left to right. Dot: a bid arrives. Bar: when the auction should end after it.</p>
      <ol>
        {sale.timeline.map((p) => (
          <li key={`${p.time}-${p.bidder}-${p.amount}`} className={p.mark ? 'wrong' : ''}>
            <span>
              {p.at} · Bidder {p.bidder} · {p.money} · {p.mark?.startsWith('wrongly') ? '' : p.accepted ? 'taken' : 'refused'}
              {p.mark ? (p.mark.startsWith('wrongly') ? p.mark : ` · ${p.mark}`) : ''} · end {p.endText}
            </span>
            <svg height="14" width="100%" aria-hidden="true">
              <line x1={x(p.time)} x2={x(p.end)} y1="7" y2="7" className="wait" />
              <circle cx={x(p.time)} cy="7" r="5" className={p.mark ? 'bad' : p.accepted ? 'ok' : 'no'} />
              <line x1={x(p.end)} x2={x(p.end)} y1="1" y2="13" className="end" />
            </svg>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function SaleCard({ sale, open, toggle }: { sale: Sale; open: boolean; toggle: () => void }) {
  return (
    <li className={`sale ${sale.outcome}`}>
      <div className="head">
        <span className="state">{sale.word}</span>
        <h3>{sale.address}</h3>
        <button type="button" className="quiet" aria-expanded={open} onClick={toggle}>
          {open ? 'Hide its last minutes' : 'Show its last minutes'}
        </button>
      </div>
      <p>{sale.reason}</p>
      {sale.role && (
        <p className="ask">
          <b>{sale.role}:</b> {sale.question}
        </p>
      )}
      {open && <Timeline sale={sale} />}
    </li>
  );
}

/** At most 3 seconds of a clock running from 1 PM to the stop. */
export function Play({ until, done }: { until: number; done: () => void }) {
  const [t, setT] = useState(START);
  const finish = useRef(done);
  finish.current = done;
  useEffect(() => {
    const began = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const part = Math.min(1, (now - began) / 2500);
      setT(START + Math.round((until - START) * part));
      if (part < 1) frame = requestAnimationFrame(step);
      else finish.current();
    });
    // A hidden tab gets no frames.
    const limit = setTimeout(() => finish.current(), 3500);
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(limit);
    };
  }, [until]);
  return (
    <div className="play" role="status">
      <span className="time">{clock(t)}</span>
      <span>The afternoon is running.</span>
      <button type="button" className="quiet" onClick={done}>
        Skip
      </button>
    </div>
  );
}

export function Counts() {
  const { releases: r, sales: s } = summary;
  const span = (x: { mid: number; low: number; high: number }) => `${x.mid} s (${x.low} to ${x.high})`;
  const releaseRows: [string, string | number, string | number][] = [
    ['Faulty releases let through (of 30)', r.ours.letThrough, r.usual.letThrough],
    ['Good releases stopped for nothing (of 30)', r.ours.stoppedForNothing, r.usual.stoppedForNothing],
    ['Faulty releases stopped by chance, before any wrong answer', r.ours.stoppedBeforeAnyWrong, r.usual.stoppedBeforeAnyWrong],
    ['From first wrong answer to stop: middle (range)', span(r.ours.seconds), span(r.usual.seconds)],
  ];
  const saleRows: [string, number, number][] = [
    [`Should have opened again, left closed (of ${s.shouldOpen})`, s.ours.shouldOpenLeftClosed, s.hurried.shouldOpenLeftClosed],
    [`Opened again for nothing (of ${s.total - s.shouldOpen})`, s.ours.openedForNothing, s.hurried.openedForNothing],
    [`Given to a person to decide (of ${s.total})`, s.ours.sentToPerson, s.hurried.sentToPerson],
  ];
  const table = (a: string, b: string, rows: [string, string | number, string | number][]) => (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th></th>
            <th>{a}</th>
            <th>{b}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([what, x, y]) => (
            <tr key={what}>
              <th>{what}</th>
              <td>{x}</td>
              <td>{y}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return (
    <>
      <p>
        60 made-up releases, 30 good and 30 faulty in three ways. The usual guard compares error share and response time of both versions every 5
        minutes and tests the share of refused bids at 1 percent. Three bad readings stop it.
      </p>
      {table('Judging each answer again', 'The usual guard', releaseRows)}
      <p>
        {s.total} made-up sales with a lost or wrongly taken bid. The hurried rule opens every house again that refused a bid in its last 10 seconds.
        The cases were written by the author of the rules, so no errors there is to be expected. The price is the many sales given to a person.
      </p>
      {table('The rules on this page', 'The hurried rule', saleRows)}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Kind of release</th>
              <th>Releases</th>
              <th>Stopped here</th>
              <th>Stopped by the usual guard</th>
            </tr>
          </thead>
          <tbody>
            {r.ours.byKind.map((k, i) => (
              <tr key={k.kind}>
                <th>
                  {k.faulty ? 'Faulty: ' : 'Good: '}
                  {k.kind}
                </th>
                <td>{k.total}</td>
                <td>{k.stopped}</td>
                <td>{r.usual.byKind[i]?.stopped}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
