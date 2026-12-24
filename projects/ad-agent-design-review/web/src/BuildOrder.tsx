import type { Roadmap, Settings, Start } from "./types";
import { NumberField } from "./ReviewPage";
import { count, usd } from "./view";

type Props = {
  start: Start; plan: Roadmap; settings: Settings; onSettings: (s: Settings) => void; onHorizon: (n: number) => void;
  onValue: (index: number, n: number) => void; onOpen: (index: number) => void;
};

export default function BuildOrder({ start, plan, settings, onSettings, onHorizon, onValue, onOpen }: Props) {
  const title = (u: string) => start.controls[u].title;
  const first = plan.order[0];
  const lead = plan.value_usd - plan.popular_usd;
  const weeks = (u: string) => settings.weeks[u] ?? start.controls[u].weeks;
  return (
    <>
      <section className="verdict neutral" aria-live="polite">
        <h1>{first ? `Build first: ${title(first.use)}` : "Nothing is worth building in this time"}</h1>
        <p>{first ? `This order earns ${usd(plan.value_usd)} in ${count(plan.horizon, "week")}.${lead > 1 ? ` Starting with what most designs ask for earns ${usd(lead)} less.` : ""}` : `What is live now earns ${usd(plan.value_usd)} in ${count(plan.horizon, "week")}.`}</p>
        <p className="quiet">One platform team builds one shared control at a time. A design goes live when some set of finished controls closes all its paths inside its limits.</p>
      </section>
      <section className="panel">
        <h2>Order</h2>
        <div className="scroll"><table className="order">
          <thead><tr><th>Control</th><th className="time">Weeks 0 to {plan.horizon}</th><th>What it releases</th></tr></thead>
          <tbody>{plan.order.map((s, i) => (
            <tr key={s.use}><th>{i + 1}. {title(s.use)}<br /><span>week {s.starts} to {s.ends}</span></th>
              <td className="time"><div className="track">
                <i style={{ left: `${(s.starts / plan.horizon) * 100}%`, width: `${((s.ends - s.starts) / plan.horizon) * 100}%` }} />
                {s.releases.length > 0 && <em style={{ left: `${(s.ends / plan.horizon) * 100}%` }} />}
              </div></td>
              <td>{s.why}</td></tr>))}
          </tbody>
        </table></div>
        {plan.skip.length > 0 && <><h3>Do not start</h3>
          <ul className="plain">{plan.skip.map((s) => <li key={s.use}><strong>{title(s.use)}.</strong> {s.why}</li>)}</ul></>}
      </section>
      <div className="split even">
        <section className="panel">
          <h2>Designs waiting</h2>
          <div className="scroll"><table>
            <thead><tr><th>Design</th><th>Worth a month, $</th><th>Goes live</th></tr></thead>
            <tbody>{plan.designs.map((d, i) => (
              <tr key={i}><th><button className="link" onClick={() => onOpen(i)}>{d.name}</button></th>
                <td><NumberField label={`Worth a month: ${d.name}`} value={d.value_per_month} step={5000} onCommit={(n) => onValue(i, n)} /></td>
                <td className={d.week === null ? "bad" : ""}>{d.week === null ? d.why : d.week === 0 ? "Now" : `After week ${d.week}`}</td></tr>))}
            </tbody>
          </table></div>
        </section>
        <section className="panel">
          <h2>What a control takes to build</h2>
          <div className="scroll"><table>
            <thead><tr><th>Control</th><th>Weeks</th><th>Already built</th></tr></thead>
            <tbody>{Object.keys(start.controls).map((u) => (
              <tr key={u}><th>{title(u)}</th>
                <td><NumberField label={`Weeks: ${title(u)}`} value={weeks(u)} step={1} onCommit={(n) => onSettings({ ...settings, weeks: { ...settings.weeks, [u]: Math.min(104, n) } })} /></td>
                <td><input type="checkbox" aria-label={`Already built: ${title(u)}`} checked={settings.built.includes(u)}
                  onChange={(e) => onSettings({ ...settings, built: e.target.checked ? [...settings.built, u] : settings.built.filter((x) => x !== u) })} /></td></tr>))}
              <tr><th>Look ahead, weeks</th><td><NumberField label="Look ahead, weeks" value={plan.horizon} step={1} onCommit={(n) => onHorizon(Math.min(156, Math.max(1, n)))} /></td><td /></tr>
            </tbody>
          </table></div>
          <p className="quiet">The design review uses the same weeks and the same list of built controls to price a fix.</p>
        </section>
      </div>
    </>
  );
}
