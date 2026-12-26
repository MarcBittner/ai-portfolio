import { useState } from "react";
import type { ReactNode } from "react";
import { Span, Tag, save } from "./App";
import { CURVE_DAYS, DAY, isOut } from "./engine";
import type { Arm, Decision, Judged, Plan, Session } from "./engine";
import { day, days, endOf, next, num, pct, pts, stamp, toCsv, why } from "./io";
import type { Experiment } from "./sample";

const ARMS: [Arm, string][] = [["new", "New version"], ["old", "Old version"]];

function Curve({ j, window }: { j: Judged; window: number }) {
  if (!j.curveHomes.new || !j.curveHomes.old) return <p className="small">No home is {CURVE_DAYS} days old yet, so there is no curve to draw.</p>;
  const top = Math.max(0.1, Math.ceil(Math.max(...j.curve.new, ...j.curve.old) * 10) / 10);
  const x = (d: number) => 44 + (d / CURVE_DAYS) * 366, y = (v: number) => 214 - (v / top) * 190;
  const line = (a: Arm) => j.curve[a].map((v, d) => `${x(d)},${y(v)}`).join(" ");
  const end = (a: Arm) => y(j.curve[a][CURVE_DAYS]);
  const apart = Math.abs(end("new") - end("old")) < 18 ? (end("new") <= end("old") ? [-8, 10] : [10, -8]) : [4, 4];
  return (
    <figure>
      <figcaption>Homes that asked for help again, by days since the first session</figcaption>
      <svg viewBox="0 0 520 250" role="img" aria-label={`After 1 day ${pct(j.curve.new[1])} with the new version and ${pct(j.curve.old[1])} with the old one. After ${window} days ${pct(j.curve.new[window])} and ${pct(j.curve.old[window])}.`}>
        {[0, 0.5, 1].map((f) => <g key={f}><line x1="44" x2="410" y1={y(top * f)} y2={y(top * f)} stroke="#dfe5e5" /><text x="38" y={y(top * f) + 5} textAnchor="end">{Math.round(top * f * 100)}%</text></g>)}
        {[1, 7, 14].map((d) => <text key={d} x={x(d)} y="234" textAnchor="middle">day {d}</text>)}
        <line x1={x(window)} x2={x(window)} y1="20" y2="214" stroke="#a86400" strokeDasharray="4 4" /><text x={x(window) + 5} y="18" className="mark">you count here</text>
        <polyline points={line("old")} fill="none" stroke="#6b7777" strokeWidth="2.5" strokeDasharray="7 4" /><polyline points={line("new")} fill="none" stroke="#0f6fa8" strokeWidth="3" />
        <text x="416" y={end("new") + apart[0]} fill="#0f6fa8" fontWeight="700">New {pct(j.curve.new[CURVE_DAYS])}</text><text x="416" y={end("old") + apart[1]}>Old {pct(j.curve.old[CURVE_DAYS])}</text>
      </svg>
      <p className="small">From the {num(j.curveHomes.new + j.curveHomes.old)} homes that are at least {CURVE_DAYS} days old.</p>
    </figure>
  );
}

const HOMES: [string, string, (s: Session, w: number) => boolean][] = [
  ["later", 'Tapped "fixed", then called after the first day', (s, w) => s.saidFixed && s.called !== null && s.called > s.started + DAY && s.called <= s.started + w * DAY],
  ["same", 'Tapped "fixed", then called within a day', (s) => s.saidFixed && s.called !== null && s.called <= s.started + DAY],
  ["tech", "A technician was sent", (s, w) => s.technician !== null && s.technician <= s.started + w * DAY],
  ["all", "All sessions", () => true],
];

function Homes({ x }: { x: Experiment }) {
  const [kind, setKind] = useState("later"), [arm, setArm] = useState<Arm>("new");
  const pick = HOMES.find((h) => h[0] === kind)![2];
  const rows = x.log.filter((s) => s.arm === arm && !isOut(s, x.plan.leaveOut) && pick(s, x.plan.window));
  return (
    <details><summary>See the homes behind these numbers</summary>
      <div className="fields"><label>Show<select value={kind} onChange={(e) => setKind(e.target.value)}>{HOMES.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
        <label>Version<select value={arm} onChange={(e) => setArm(e.target.value as Arm)}>{ARMS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label></div>
      <p className="small">{num(rows.length)} sessions, recent ones included{rows.length > 25 ? "; the last 25 are shown" : ""}. Times are UTC.</p>
      <div className="scroll"><table className="wide"><thead><tr><th>Home</th><th>Provider</th><th>App</th><th>Started</th><th>Tapped "fixed"</th><th>Called</th><th>Technician</th></tr></thead>
        <tbody>{rows.slice(-25).reverse().map((s, i) => <tr key={i}><td>{s.home}</td><td>{s.provider}</td><td>{s.app}</td><td>{stamp(s.started).replace("T", " ").replace("Z", "")}</td><td>{s.saidFixed ? "yes" : "no"}</td><td>{stamp(s.called).replace("T", " ").replace("Z", "") || "no"}</td><td>{stamp(s.technician).replace("T", " ").replace("Z", "") || "no"}</td></tr>)}</tbody></table></div>
      <button onClick={() => save(`${x.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-log.csv`, toCsv(x.log), "text/csv")}>Download this log as CSV</button>
    </details>
  );
}

export default function Detail({ x, d, setPlan, close, remove }: { x: Experiment; d: Decision; setPlan: (p: Partial<Plan>, what: string) => void; close: () => void; remove?: () => void }) {
  const [gain, setGain] = useState(String(Math.round(x.plan.minGain * 1000) / 10)), [share, setShare] = useState(String(Math.round(x.plan.share * 100)));
  const j = d.judged, cuts = x.plan.leaveOut ?? [];
  const label = (c: { field: string; value: string }) => `${c.field === "app" ? "app version" : "provider"} ${c.value}`;
  const inside = (t: string, a: number, b: number) => t.trim() !== "" && Number(t) >= a && Number(t) <= b;
  const versions = (["app", "provider"] as const).flatMap((field) => { const v = [...new Set(x.log.map((s) => s[field]))].sort(); return v.length > 1 && v.length <= 60 ? v.map((value) => ({ field, value })) : []; });
  const rows: [string, (a: Arm) => ReactNode][] = [
    ["Homes in the test", (a) => num(j.arms[a].homes)],
    [`Too recent: under ${days(x.plan.window)} old`, (a) => num(j.arms[a].homes - j.arms[a].counted)],
    ['Tapped "fixed"', (a) => share1(j.arms[a].said, j.arms[a].counted)],
    [`Asked for help again within ${days(x.plan.window)}`, (a) => share1(j.arms[a].back, j.arms[a].counted)],
    ['Tapped "fixed", then asked for help again', (a) => share1(j.arms[a].said - j.arms[a].fixed, j.arms[a].said, `of ${num(j.arms[a].said)}`)],
    ["Technician sent", (a) => share1(j.arms[a].tech, j.arms[a].counted)],
    ['Fixed the first time: tapped "fixed" and stayed away', (a) => share1(j.arms[a].fixed, j.arms[a].counted)],
  ];
  return (
    <section className="open">
      <div className="bar"><h2>{x.name} <Tag d={d} /></h2><button onClick={close}>Close</button></div>
      <p>{x.idea}</p>
      <p className={`verdict v-${d.call}`}><b>{why(d, x.plan)}</b> {next(d)}</p>
      <div className="btns">
        {d.culprit && <button className="main" onClick={() => setPlan({ leaveOut: [...cuts, d.culprit!] }, `Judged without ${label(d.culprit!)}, in both versions.`)}>Leave out {label(d.culprit)}</button>}
        {cuts.map((c) => <button key={label(c)} onClick={() => setPlan({ leaveOut: cuts.filter((k) => k !== c) }, `${label(c).replace(/^./, (l) => l.toUpperCase())} counts again.`)}>Put {label(c)} back</button>)}
        {remove && <button onClick={remove}>Remove this test</button>}
      </div>
      {cuts.length > 0 && <p className="small">{num(j.removed)} sessions are left out, from both versions alike.</p>}
      <div className="two">
        <Curve j={j} window={x.plan.window} />
        <div className="scroll"><table><thead><tr><th>Homes</th>{ARMS.map(([a, t]) => <th key={a}>{t}</th>)}</tr></thead>
          <tbody>{rows.map(([t, f], i) => <tr key={t} className={i === rows.length - 1 ? "total" : ""}><td>{t}</td><td>{f("new")}</td><td>{f("old")}</td></tr>)}</tbody></table>
          {d.rest && <p className="small">Curve and table count all providers. The call is made without {d.keepOut.join(" and ")}: the gain is then {pts(d.rest.gain)} points, from {num(d.rest.arms.new.counted + d.rest.arms.old.counted)} homes.</p>}
          {j.both > 0 && <p className="small">{num(j.both)} homes saw both versions and are not counted.</p>}</div>
      </div>
      <h3>By provider</h3>
      <div className="scroll"><table className="wide stack"><thead><tr><th>Provider</th><th>Homes new / old</th><th>Fixed first time, new</th><th>Fixed first time, old</th><th>Difference, points</th><th>Range</th></tr></thead>
        <tbody>{j.providers.map((p) => <tr key={p.name}><td>{p.name}{d.keepOut.includes(p.name) && <> <span className="tag bad">keep out</span></>}</td><td data-label="Homes new / old"><span>{num(p.arms.new.homes)} / {num(p.arms.old.homes)}{p.splitP < 0.001 && <> <span className="tag warn">split is off</span></>}</span></td>
          <td data-label="Fixed, new"><span>{share1(p.arms.new.fixed, p.arms.new.counted)}</span></td><td data-label="Fixed, old"><span>{share1(p.arms.old.fixed, p.arms.old.counted)}</span></td>
          <td data-label="Difference">{d.call === "repair" ? "not to be trusted yet" : p.arms.new.counted && p.arms.old.counted ? pts(p.range.value) : "n/a"}</td><td data-label="Range">{d.call !== "repair" && p.arms.new.counted > 0 && p.arms.old.counted > 0 && <Span {...p.range} need={x.plan.minGain} />}</td></tr>)}</tbody></table></div>
      <h3>Rules of this test</h3>
      <div className="fields three">
        <label>Smallest gain worth shipping, points<input inputMode="decimal" value={gain} onChange={(e) => { setGain(e.target.value); if (inside(e.target.value, 0.5, 30)) setPlan({ minGain: Number(e.target.value) / 100 }, `A gain now has to reach ${Number(e.target.value)} points.`); }} />{!inside(gain, 0.5, 30) && <span className="error" role="alert">Enter 0.5 to 30.</span>}</label>
        <label>Homes that should get the new version, %<input inputMode="numeric" value={share} onChange={(e) => { setShare(e.target.value); if (inside(e.target.value, 1, 99)) setPlan({ share: Number(e.target.value) / 100 }, `The planned split is now ${Number(e.target.value)}% new.`); }} />{!inside(share, 1, 99) && <span className="error" role="alert">Enter 1 to 99.</span>}</label>
        <label>Last day to decide<input type="date" value={new Date(x.plan.lastDay).toISOString().slice(0, 10)} onChange={(e) => { const t = Date.parse(e.target.value); if (t > 0 && t < 4e12) setPlan({ lastDay: t }, `The last day is now ${day(t)}.`); }} /></label>
      </div>
      {versions.length > 0 && <label className="narrow">Judge without<select value="" onChange={(e) => { const c = versions[Number(e.target.value)]; setPlan({ leaveOut: [...cuts, c] }, `Judged without ${label(c)}, in both versions.`); }}>
        <option value="">Choose an app version or provider</option>{versions.map((c, i) => (cuts.some((k) => k.field === c.field && k.value === c.value) ? null : <option key={label(c)} value={i}>{label(c)}</option>))}</select></label>}
      <Homes x={x} />
      <p className="small">The log of this test ends on {day(endOf(x.log))}.</p>
    </section>
  );
}
const share1 = (n: number, of: number, base = "homes") => (of ? <>{pct(n / of)} <span className="count">{num(n)} {base}</span></> : <>none yet</>);
