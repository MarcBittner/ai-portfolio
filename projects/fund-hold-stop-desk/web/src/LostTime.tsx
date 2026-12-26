import { burden, totalWeeks, type Decision } from "./engine";
import { CALLS, money, num } from "./explain";
import type { Data } from "./types";

export function LostTime({ data, c }: { data: Data; c: Decision }) {
  const b = burden(data), s = data.settings;
  if (!b.incidents) return <section><h2>No incidents in the log</h2><p>Paste them under Your data to see where the weeks go.</p></section>;
  const most = Math.max(...Object.values(b.cells).flatMap((r) => Object.values(r)));
  return (
    <section>
      <h2>Where it hurts is not always where it breaks</h2>
      <p>
        {b.loudest && <><b>{b.loudest.name}</b> shows up in {b.loudest.incidents} of {b.incidents} incidents. {Math.round(b.loudest.topShare * 100)}% of the hours lost there trace back to <b>{b.loudest.topCause}</b>. </>}
        Of all {num(b.hours)} engineer hours lost, {num(b.causes[0].hours)} come from {b.causes[0].name}.
      </p>
      <h3>Engineer hours: where it showed, and what caused it</h3>
      <p className="small swipe">Swipe the table sideways to see every cause.</p>
      <div className="scroll"><table className="matrix">
        <thead><tr><th>Showed in</th>{b.causes.map((x) => <th key={x.name}>{x.name}</th>)}<th>All</th></tr></thead>
        <tbody>{b.screens.map((r) => (
          <tr key={r.name}><th>{r.name}</th>{b.causes.map((x) => {
            const h = b.cells[r.name][x.name] ?? 0;
            return <td key={x.name} style={h ? { background: `rgba(196, 84, 62, ${0.08 + 0.5 * (h / (most || 1))})` } : undefined}>{h ? num(h) : ""}</td>;
          })}<td><b>{num(r.hours)}</b></td></tr>
        ))}</tbody>
      </table></div>
      <h3>What each cause costs, and what would remove it</h3>
      <div className="scroll"><table className="stack">
        <thead><tr><th>Cause</th><th>Incidents</th><th>Engineer hours</th><th>Funding stopped, hours</th><th>Cost in this log</th><th className="wide">Work that removes it</th></tr></thead>
        <tbody>{b.causes.map((x) => {
          const fixes = data.work.filter((w) => w.fixes === x.name && w.removes);
          return (
            <tr key={x.name}><th>{x.name}</th><td data-label="Incidents">{x.incidents}</td><td data-label="Engineer hours">{num(x.hours)}</td><td data-label="Funding stopped, hours">{num(x.stopped)}</td>
              <td data-label="Cost in this log">{money((x.hours / 40) * s.weekCost + x.stopped * s.stopCost)}</td>
              <td className="wide">{fixes.length ? fixes.map((w) => <div key={w.name}>{w.name}: {num(w.removes)}% for {num(totalWeeks(w))} weeks. <b>{CALLS[c.calls.find((k) => k.name === w.name)!.call].tag}</b></div>) : "Nothing on the list. Nobody has asked for this repair."}</td></tr>
          );
        })}</tbody>
      </table></div>
      <p className="small">Cost = engineer hours ÷ 40 × ${s.weekCost.toLocaleString("en-US")} a week, plus hours with funding stopped × ${s.stopCost.toLocaleString("en-US")}. An incident that several teams worked on counts its stopped hours once.</p>
    </section>
  );
}
