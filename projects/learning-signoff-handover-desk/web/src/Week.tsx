import type { Board, Read, Sample, Settings, Stage } from "./types";
import { adjust, hours, STATE } from "./view";

export function Matrix({ board, sample, selected, onSelect }: {
  board: Board; sample: Sample; selected?: { group: string; stage: Stage }; onSelect: (group: string, stage: Stage) => void;
}) {
  const stages = Object.keys(sample.stages) as Stage[];
  return (
    <div className="scroll">
      <table className="matrix">
        <thead>
          <tr><th>Team lead of</th>{stages.map((s) => <th key={s}>{sample.stages[s]}</th>)}<th>Time saved</th></tr>
        </thead>
        <tbody>
          {board.groups.map((g) => (
            <tr key={g}>
              <th scope="row">{g}</th>
              {stages.map((s) => {
                const c = board.cells[g][s];
                const on = selected?.group === g && selected.stage === s;
                return (
                  <td key={s}>
                    <button className={`cell ${c.state}`} aria-pressed={on} onClick={() => onSelect(g, s)}
                      aria-label={`${g}, ${sample.stages[s]}: ${STATE[c.state].name}`}>
                      <b>{STATE[c.state].name}</b>
                      <small>{c.flaws ? `caught ${c.caught} of ${c.flaws} flaws` : c.reads ? "no flaw met yet" : "no double read"}</small>
                      <small>{c.open_due} due</small>
                    </button>
                  </td>
                );
              })}
              <td className="speed">
                {board.speed[g] ? <><b>{board.speed[g].after_rework}%</b><small>{board.speed[g].at_signoff}% before rework</small></> : "no times"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Slider({ label, value, min, max, step, show, onChange }: {
  label: string; value: number; min: number; max: number; step: number; show: string; onChange: (v: number) => void;
}) {
  return (
    <label className="slider">
      <span>{label} <b>{show}</b></span>
      <input type="range" min={min} max={Math.max(max, value)} step={step} value={value} onChange={(e) => onChange(+e.target.value)} />
    </label>
  );
}

export function Hours({ board, sample, settings, onSettings, onOpen, onSelect }: {
  board: Board; sample: Sample; settings: Settings; onSettings: (s: Settings) => void;
  onOpen: (id: string) => void; onSelect: (group: string, stage: Stage) => void;
}) {
  const p = board.plan;
  const set = (change: Partial<Settings>) => onSettings(adjust(settings, change));
  const total = p.reads.reduce((n, r) => n + r.minutes, 0);
  const line = (r: Read, peer = false) => (
    <li key={r.work_id}>
      <span><b>{r.work_id}</b> {r.title}<small>{r.group}, {sample.stages[r.stage]} · {r.minutes} min · {peer ? `read by the lead of ${r.reader}` : r.why}{r.lead_ready ? "" : " · lead has not read it yet"}</small></span>
      <button className="quiet" onClick={() => onOpen(r.work_id)}>Open</button>
    </li>
  );
  return (
    <section className="panel hours" aria-label="Your hours this week">
      <h2>Your hours this week</h2>
      <Slider label="Hours for reading and coaching" value={settings.hours} min={0} max={30} step={0.5} show={`${settings.hours} h`} onChange={(v) => set({ hours: v })} />
      <Slider label="Kept for coaching leads" value={settings.coaching_hours} min={0} max={settings.hours} step={0.5} show={`${settings.coaching_hours} h`} onChange={(v) => set({ coaching_hours: v })} />
      <Slider label="Peer reading per released lead" value={settings.peer_hours} min={0} max={5} step={0.5} show={`${settings.peer_hours} h`} onChange={(v) => set({ peer_hours: v })} />
      <Slider label="Flaws a lead must catch" value={Math.round(settings.catch_bar * 100)} min={50} max={100} step={5} show={`${Math.round(settings.catch_bar * 100)}%`} onChange={(v) => set({ catch_bar: v / 100 })} />

      {p.waiting.length > 0 && (
        <div className="waits">
          <h3>Waits, {hours(p.waiting_minutes)} short</h3>
          <ul className="lines">{p.waiting.map((r) => line(r))}</ul>
          <p><b>What to stop:</b></p>
          <ul>{p.stop.map((s) => <li key={s}>{s}</li>)}</ul>
          {p.waiting_without_coaching < p.waiting.length && settings.coaching_hours > 0 && (
            <p>With no coaching this week, {p.waiting_without_coaching} would wait instead of {p.waiting.length}. The same reading comes back next week, because no lead gets closer to signing off alone.</p>
          )}
        </div>
      )}
      <h3>You read, {hours(total)}{p.used_minutes > 0 && ` left, ${hours(p.used_minutes)} done`}</h3>
      <ul className="lines">{p.reads.map((r) => line(r))}</ul>
      {p.reads.length === 0 && <p className="muted">Nothing fits or nothing is due.</p>}
      <h3>You coach</h3>
      {p.coaching.length === 0 && <p className="muted">No hour is left for coaching, or no coaching would save reading.</p>}
      <ul className="lines">
        {p.coaching.map((c) => (
          <li key={c.group + c.stage}>
            <span><b>{c.group}, {sample.stages[c.stage]}</b>, 1 h<small>Gives back {hours(c.minutes_back)} a week at this volume. {c.focus ? `Start with: ${sample.standard[c.focus].name.toLowerCase()}.` : c.why}</small></span>
            <button className="quiet" onClick={() => onSelect(c.group, c.stage)}>Evidence</button>
          </li>
        ))}
      </ul>
      {p.peer_reads.length > 0 && (
        <details>
          <summary>Released leads read {p.peer_reads.length} paired piece(s) for you</summary>
          <ul className="lines">{p.peer_reads.map((r) => line(r, true))}</ul>
        </details>
      )}
    </section>
  );
}
