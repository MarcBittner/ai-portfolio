import type { Commit } from "./App";
import type { Overview, System, Workspace } from "./types";
import { fmt, monday, plural, timeline, usd } from "./view";
import { DateInput, NumberField } from "./NumberField";

const WEEK = 38;

type Props = { ws: Workspace; view: Overview; commit: Commit; open: (t: string | System) => void };

export function Order({ ws, view, commit, open }: Props) {
  const { weeks, bars } = timeline(ws.as_of, view.order, view.items);
  const lost = new Set(ws.lost_weeks.map(monday));
  const width = weeks.length * WEEK;
  const name = (id: string) => ws.systems.find((s) => s.id === id)!.name;
  const toggle = (week: string) =>
    commit((now) => {
      const had = now.lost_weeks.map(monday);
      return { set: { lost_weeks: had.includes(week) ? had.filter((w) => w !== week) : [...had, week].sort() } };
    });
  const pinned = ws.systems.filter((s) => ws.protect.includes(s.id) && s.notice === "none" && view.order.includes(s.id));
  const set = (field: keyof Workspace) => (value: number) => commit({ set: { [field]: value } });

  return (
    <section>
      <h2>Order of work</h2>
      <p>
        {view.summary.proven ? "No other order does better" : "A good order, not proven to be the best,"} under these
        rules: {pinned.length > 0 && "keep what is pinned, then "}no site without a tool, then the least money. Click a
        week the team will lose and the plan is worked out again.
      </p>
      <div className="settings">
        <label>
          Plan date
          <DateInput value={ws.as_of} set={(as_of) => commit({ set: { as_of } })} />
        </label>
        <NumberField label="Team hours a week" value={ws.team_hours} min={1} max={2000} set={set("team_hours")} />
        <NumberField label="Days to spare before a letter" value={ws.spare_days} max={90} set={set("spare_days")} />
        <NumberField label="People in both companies" value={ws.headcount} min={1} max={100000} set={set("headcount")} />
        <NumberField label="Minutes to move one person" value={ws.minutes_per_person} max={600} set={set("minutes_per_person")} />
      </div>
      {ws.contractor_hours > 0 && ws.contractor_weeks > 0 && (
        <p className="note">
          Outside help: {ws.contractor_hours} h a week for {plural(ws.contractor_weeks, "week")}, {usd(view.summary.contractor)}.{" "}
          <button className="link" onClick={() => commit({ set: { contractor_hours: 0, contractor_weeks: 0 } })}>Remove</button>
        </p>
      )}
      {pinned.map((s) => (
        <p className="note" key={s.id}>
          Pinned to be off before its contract ends: {s.name}.{" "}
          <button className="link" onClick={() => commit((now) => ({ set: { protect: now.protect.filter((p) => p !== s.id) } }))}>Remove</button>
        </p>
      ))}
      {!bars.length ? <p>Every retired tool is off.</p> : (
        <div className="scroll">
          <div className="chart" style={{ gridTemplateColumns: `minmax(150px, 230px) ${width}px` }}>
            <span className="corner">Weeks from</span>
            <div className="weeks" style={{ gridTemplateColumns: `repeat(${weeks.length}, ${WEEK}px)` }}>
              {weeks.map((w) => (
                <button key={w} aria-pressed={lost.has(w)} title={`Week of ${fmt(w)}: ${lost.has(w) ? "lost" : "working"}`}
                  onClick={() => toggle(w)}>
                  {fmt(w, false).split(" ").map((p) => <span key={p}>{p}</span>)}
                </button>
              ))}
            </div>
            {bars.map((b) => {
              const it = view.items[b.id];
              const sent = ws.systems.find((s) => s.id === b.id)!.notice === "sent";
              return (
                <div className="line" key={b.id}>
                  <button className="link" onClick={() => open(b.id)}>
                    {name(b.id)} <small>{Math.round(it.hours * 10) / 10} h</small>
                    {(it.outcome === "gap" || it.outcome === "renews") && <small className="late">off too late</small>}
                  </button>
                  <div className={`track ${it.outcome}`} style={{ width, backgroundSize: `${WEEK}px 100%` }}>
                    {weeks.map((w, n) => lost.has(w) && <i key={w} className="lost" style={{ left: n * WEEK, width: WEEK }} />)}
                    {b.wait[1] > b.wait[0] && (
                      <i className="parallel" style={{ left: b.wait[0] * WEEK, width: (b.wait[1] - b.wait[0]) * WEEK }} />
                    )}
                    {it.hours > 0 && (
                      <i className="work" style={{ left: b.work[0] * WEEK, width: Math.max(3, (b.work[1] - b.work[0]) * WEEK) }} />
                    )}
                    {!sent && b.notice !== null && (
                      <i className="letter" title={`Notice due ${fmt(it.notice_by)}`} style={{ left: b.notice * WEEK }} />
                    )}
                    {b.end !== null && (
                      <i className="end" title={`Contract ends ${fmt(it.contract_end)}`} style={{ left: b.end * WEEK }} />
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
      <p className="legend">
        <span><i className="work" />Work</span>
        <span><i className="parallel" />Both run side by side</span>
        <span><i className="letter" />Last day for notice</span>
        <span><i className="end" />Contract ends</span>
        <span><i className="work late" />Off too late</span>
      </p>
    </section>
  );
}
