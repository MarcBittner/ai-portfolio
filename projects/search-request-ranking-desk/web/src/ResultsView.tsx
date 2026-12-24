import { useState } from "react";
import type { Update } from "./App";
import { factorFor, KINDS, num } from "./engine/forecast";
import { readResult, type Reading, type Shipped } from "./engine/results";
import type { State } from "./store";

const signed = (n: number) => `${Math.round(n) < 0 ? "−" : "+"}${num(Math.abs(n))}`;
const signedPct = (n: number) => `${n < 0 ? "−" : "+"}${Math.abs(n * 100).toFixed(0)}%`;
const pct0 = (n: number) => `${Math.round(n * 100)}%`;

export function ResultsView({ state, update }: { state: State; update: Update }) {
  return (
    <>
      <section className="lead"><h1>Did the work do it, or was it the brand and the market?</h1>
        <p>Changed pages are compared with similar pages nobody touched. Searches with the brand name are kept apart. What a change really brought then corrects the forecast for work of the same kind.</p></section>
      {state.shipped.map((s) => <Result key={s.change} s={s} state={state} update={update} />)}
      {!state.shipped.length && <p>No finished work loaded. Paste weekly numbers under "Data and rules".</p>}
    </>
  );
}

function Result({ s, state, update }: { s: Shipped; state: State; update: Update }) {
  let r: Reading;
  try { r = readResult(s); } catch (e) { return <section className="panel"><h2>{s.change}</h2><p className="error">Cannot be read yet: {(e as Error).message}</p></section>; }
  const { learned } = state.desk, used = learned.some((l) => l.change === s.change);
  const others = learned.filter((l) => l.change !== s.change);
  const next = [...others, { change: s.change, kind: s.kind, ratio: r.ratio }];
  const up = r.before ? r.total / r.before : 0;
  const verdict = { worked: `The work did ${signedPct(r.workShare)}`, hurt: `The work did ${signedPct(r.workShare)}`, unclear: `The work did ${signedPct(r.workShare)}, which is within normal wobble` }[r.verdict];
  const toggle = () => update(used ? `Took back the result of "${s.change}"` : `Used the result of "${s.change}"`, (x) => ({ ...x, desk: { ...x.desk, learned: used ? others : next } }));
  const parts: [string, number, string][] = [
    ["Brand searches", r.brand, "People who typed the brand name, for example after a video or an email"],
    ["The market", r.market, "What similar untouched pages gained or lost at the same time, such as an algorithm update"],
    ["The work itself", r.work, r.verdict === "unclear" ? `Could be chance: normal wobble is ±${num(r.noise)}` : `Clear of normal wobble, which is ±${num(r.noise)}`],
  ];
  const most = Math.max(...parts.map(([, n]) => Math.abs(n)), 1);
  return (
    <section className="panel result">
      <h2>{s.change}</h2>
      <p className="verdict">Visits went {signedPct(up)}. <b>{verdict}.</b></p>
      <div className="split">
        <div className="scroll"><table>
          <caption>Change in visits per 28 days, {num(r.before)} to {num(r.after)}</caption>
          <tbody>
            {parts.map(([name, n, note]) => (
              <tr key={name}><th scope="row">{name}</th><td className="n">{signed(n)}</td>
                <td className="bar" aria-hidden="true"><i className={n < 0 ? "neg" : "pos"} style={{ width: `${(Math.abs(n) / most) * 50}%` }} /></td><td>{note}</td></tr>))}
            <tr className="total"><th scope="row">All together</th><td className="n">{signed(r.total)}</td><td /><td /></tr>
          </tbody>
        </table></div>
        <Weeks s={s} r={r} />
      </div>
      <p>Forecast before the work, at full gain: {num(s.forecast)}. Measured: {num(Math.max(0, r.work))}, so {pct0(r.ratio)} came true.
        {r.verdict === "unclear" && " It still counts: leaving weak results out would make every later forecast too good."}</p>
      <div className="tools"><button className={used ? "" : "primary"} onClick={toggle}>{used ? "Take it back" : "Use this result"}</button>
        <span>{KINDS[s.kind].name}: share that comes true {used ? <>is now <b>{pct0(factorFor(s.kind, learned))}</b>, without this result {pct0(factorFor(s.kind, others))}</> : <>goes from {pct0(factorFor(s.kind, learned))} to <b>{pct0(factorFor(s.kind, next))}</b></>}</span></div>
    </section>
  );
}

function Weeks({ s, r }: { s: Shipped; r: Reading }) {
  const [at, setAt] = useState<number | null>(null);
  const W = 440, H = 190, L = 44, R = 104, T = 14, B = 26, n = s.weeks.length;
  const all = [...s.weeks.map((w) => w.changed), ...r.expected], lo = Math.min(...all), hi = Math.max(...all), pad = (hi - lo) * 0.12 || 1;
  const x = (i: number) => L + (i * (W - L - R)) / (n - 1), y = (v: number) => T + ((hi + pad - v) * (H - T - B)) / (hi - lo + 2 * pad);
  const line = (vs: number[]) => vs.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const real = s.weeks.map((w) => w.changed), first = s.weeks.findIndex((w) => w.phase === "after"), cut = (x(first - 1) + x(first)) / 2;
  let a = y(real[n - 1]), b = y(r.expected[n - 1]);
  if (Math.abs(a - b) < 26) { const mid = (a + b) / 2, up = a <= b ? 1 : -1; a = mid - 13 * up; b = mid + 13 * up; }
  return (
    <figure>
      <figcaption>Non-branded visits a week</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Non-branded visits a week on the changed pages, with what the untouched pages would predict. Week ${n}: ${num(real[n - 1])} against ${num(r.expected[n - 1])}.`}
        onMouseLeave={() => setAt(null)} onMouseMove={(e) => { const box = e.currentTarget.getBoundingClientRect(); const px = ((e.clientX - box.left) / box.width) * W; setAt(Math.max(0, Math.min(n - 1, Math.round(((px - L) / (W - L - R)) * (n - 1))))); }}>
        {[lo, hi].map((v) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" /><text x={L - 6} y={y(v) + 4} textAnchor="end">{num(v)}</text></g>)}
        <line x1={cut} x2={cut} y1={T} y2={H - B} className="launch" /><text x={cut + 5} y={T + 6}>launch</text>
        <path d={line(r.expected)} className="expected" /><path d={line(real)} className="real" />
        <text x={W - R + 6} y={a + 4}>changed pages</text><text x={W - R + 6} y={b + 4}>expected</text>
        {at !== null && <><line x1={x(at)} x2={x(at)} y1={T} y2={H - B} className="cross" /><circle cx={x(at)} cy={y(real[at])} r="4" className="dot" /></>}
        <text x={L} y={H - 6}>week 1</text><text x={x(n - 1)} y={H - 6} textAnchor="end">week {n}</text>
      </svg>
      <p className="muted">{at === null ? "Point at the chart to read a week." : `Week ${at + 1}: ${num(real[at])} visits, ${num(r.expected[at])} expected from the untouched pages.`}</p>
    </figure>
  );
}
