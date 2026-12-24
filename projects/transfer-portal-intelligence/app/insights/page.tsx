import { DAYS, dayDate } from "@/lib/domain";
import { insights } from "@/lib/insights";
import { pct } from "@/lib/review";
import { view } from "@/lib/view";

export default async function Page() {
  const { vid, day } = await view();
  const d = await insights(vid, day);
  const max = Math.max(1, ...d.byDay.map((x) => x.n));
  const days = Array.from({ length: day }, (_, i) => i + 1).map((n) => ({ day: n, n: d.byDay.find((x) => x.day === n)?.n ?? 0 }));
  const net = d.teams.slice().sort((a, b) => b.net - a.net);
  const t = d.totals;
  return (
    <>
      <h1>Insights</h1>
      <p className="lead">Everything here is a live query over the athletes visible on day {day} of {DAYS}. Advance the day and the numbers move. Athletes still in the portal count as departures from their school until they commit.</p>
      <div className="stats">
        <div className="stat"><b>{t.entered}</b>entered the portal, including {t.withdrawn} who withdrew</div>
        <div className="stat"><b>{t.committed}</b>committed ({pct(t.committed, t.entered)})</div>
        <div className="stat"><b>{t.in_portal}</b>still uncommitted</div>
        <div className="stat"><b>{t.withdrawn}</b>withdrew</div>
        <div className="stat"><b>{pct(t.with_agent, t.active)}</b>of those who stayed in have an agent ({t.with_agent})</div>
        <div className="stat"><b>{d.ttc.median === null ? "n/a" : `${d.ttc.median} days`}</b>median from entry to commitment ({d.ttc.n} athletes)</div>
      </div>
      <div className="card">
        <h3>Entry volume by day</h3>
        <p className="muted">{d.before} more athletes were already in the portal before {dayDate(1)}.</p>
        <div className="scroll"><table><tbody>
          {days.map((x) => <tr key={x.day}><td style={{ width: 110 }}>{dayDate(x.day)}</td><td style={{ width: 40 }}>{x.n}</td><td><div className="bar" style={{ width: `${(100 * x.n) / max}%` }} /></td></tr>)}
        </tbody></table></div>
      </div>
      <div className="two">
        <div className="card scroll">
          <h3>Movement by conference</h3>
          <table><thead><tr><th>Conference</th><th>Left school</th><th>Arrived</th><th>Net</th></tr></thead><tbody>
            {d.conf.map((c) => <tr key={c.id}><td>{c.name}</td><td>{c.left}</td><td>{c.arrived}</td><td>{c.net > 0 ? `+${c.net}` : c.net}</td></tr>)}
          </tbody></table>
          <h3>Where committed athletes went</h3>
          {d.flow.length ? <table><thead><tr><th>From</th><th>To</th><th>Athletes</th></tr></thead><tbody>{d.flow.map((f) => <tr key={f.from_name + f.to_name}><td>{f.from_name}</td><td>{f.to_name}</td><td>{f.n}</td></tr>)}</tbody></table> : <p className="muted">No linked commitments yet.</p>}
        </div>
        <div className="card scroll">
          <h3>Movement by position</h3>
          <table><thead><tr><th>Sport</th><th>Pos.</th><th>Entered and stayed</th><th>Committed</th><th>In portal</th></tr></thead><tbody>
            {d.pos.map((p) => <tr key={p.sport + p.position}><td>{p.sport}</td><td>{p.position}</td><td>{p.entered}</td><td>{p.committed}</td><td>{p.in_portal}</td></tr>)}
          </tbody></table>
        </div>
      </div>
      <div className="two">
        <div className="card scroll">
          <h3>Net gain or loss by team</h3>
          <table><thead><tr><th>Team</th><th>Left</th><th>Arrived</th><th>Net</th></tr></thead><tbody>
            {net.map((r) => <tr key={r.id}><td>{r.name}</td><td>{r.departures}</td><td>{r.arrivals}</td><td>{r.net > 0 ? `+${r.net}` : r.net}</td></tr>)}
          </tbody></table>
        </div>
        <div className="card scroll">
          <h3>Time from entry to commitment</h3>
          <table><thead><tr><th>Days</th><th>Athletes</th><th>Share</th></tr></thead><tbody>
            {[["0 to 3", d.ttc.b1], ["4 to 7", d.ttc.b2], ["8 to 14", d.ttc.b3], ["15 or more", d.ttc.b4]].map(([l, n]) => <tr key={String(l)}><td>{l}</td><td>{n}</td><td>{pct(Number(n), d.ttc.n)}</td></tr>)}
          </tbody></table>
          <p className="muted">Average {d.ttc.avg === null ? "n/a" : d.ttc.avg.toFixed(1)} days. Only commitments whose destination is linked are counted, so approving items in Destinations review changes these numbers.</p>
        </div>
      </div>
    </>
  );
}
