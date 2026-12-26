import type { Approach, Bar, Result, Settings } from "./api.ts";
import { euro } from "./words.ts";

const MARK = { met: "✓", open: "?", missed: "✕" };
const SAYS = { met: "met", open: "not proven", missed: "missed" };

function Limit({ b, short }: { b?: Bar; short: string }) {
  if (!b) return <>–</>;
  return <span className={`limit ${b.state}`} title={b.text + (b.state === "open" ? `; ${b.need}` : "")}>
    <i aria-hidden="true">{MARK[b.state]}</i>{short} <small>{SAYS[b.state]}</small></span>;
}

export function Board({ r, settings, priced }: { r: Result; settings: Settings; priced: boolean }) {
  const lows = r.approaches.flatMap((a) => [a.low, r.raw[a.name] ?? 100, settings.min_right]);
  const from = Math.max(0, Math.floor((Math.min(...lows) - 2) / 10) * 10);
  const at = (x: number) => `${Math.min(100, Math.max(0, (100 * (x - from)) / (100 - from)))}%`;
  const ticks = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].filter((t) => t >= from && (from >= 40 || t % 20 === 0));
  const bar = (a: Approach, key: string) => a.bars.find((b) => b.key === key);
  return <div className="board">
    <div className="row head">
      <span>Approach</span><span>Share of cases right</span><span>Limits</span>{priced && <span className="num">All in, per case</span>}
    </div>
    {r.approaches.map((a) => <div key={a.name} className={`row${a.name === r.advice.pick ? " pick" : ""}`}>
      <div className="name"><b>{a.name}</b>
        <small>{a.empty ? "no case left" : `${a.cases} cases, ${a.runs} runs`}{a.always !== null && `, right every time in ${a.always}%`}</small></div>
      <div className="plotcell">
        <span className="value">{a.right}%<small>{a.low} to {a.high}</small></span>
        <div className="plot" role="img" aria-label={`${a.right}% right, likely between ${a.low}% and ${a.high}%, ${r.raw[a.name]}% in the log`}
          title={`${a.right}% right. Likely between ${a.low}% and ${a.high}%. The log said ${r.raw[a.name] ?? "nothing"}${r.raw[a.name] === undefined ? "" : "%"}.`}>
          {ticks.map((t) => <i key={t} className="tick" style={{ left: at(t) }} />)}
          <i className="floor" style={{ left: at(settings.min_right) }} />
          <i className="range" style={{ left: at(a.low), width: `calc(${at(a.high)} - ${at(a.low)})` }} />
          {r.raw[a.name] !== undefined && Math.abs(r.raw[a.name] - a.right) >= 0.1 && <i className="was" style={{ left: at(r.raw[a.name]) }} />}
          <i className="dot" style={{ left: at(a.right) }} />
        </div>
      </div>
      <div className="limits">
        <Limit b={bar(a, "right")} short={`${settings.min_right}% right`} />
        <Limit b={bar(a, "critical")} short={`${a.critical_cases} critical`} />
        <Limit b={bar(a, "seconds")} short={a.seconds === null ? "time" : `${a.seconds} s`} />
      </div>
      {priced && <div className="num price"><b>{euro(a.total)}</b><small>{euro(a.run_cost)} run, {euro(a.mistake_cost)} mistakes</small></div>}
    </div>)}
    <div className="row axis"><span />
      <div className="plotcell"><span className="value" /><div className="plot">{ticks.map((t) => <span key={t} style={{ left: at(t) }}>{t}%</span>)}</div></div>
    </div>
    <p className="key"><span><i className="dot" /> now</span><span><i className="was" /> as the log scored it</span>
      <span><i className="range" /> where the true figure likely lies (95%)</span><span><i className="floor" /> lowest score allowed</span></p>
  </div>;
}
