import { useState } from "react";
import { type Board, type CrewRow, type Move, dayNumber, letter, short } from "./api";

const TONE: Record<string, string> = {
  finished: "bad", stopped: "bad", "no-operator": "bad", late: "warn", early: "warn", past: "warn", elsewhere: "warn",
  swapped: "warn", unknown: "dunno", free: "warn", moving: "good", ok: "good",
};

export function Strip({ crew, days, move }: { crew: CrewRow; days: string[]; move?: Move }) {
  const from = move ? days.indexOf(move.start) - 8 : -1;
  const to = move ? days.findIndex((d) => d > move.end) - 8 : -1;
  const planned = (i: number) => move && from >= 0 && i >= from && (to < 0 || i < to);
  return (
    <div className="strip" role="img" aria-label={`${crew.name}: engine hours of the last eight working days, then the calendar for the next ten.`}>
      {crew.past.map((d, i) => (
        <span key={i} className="past" title={`${short(days[i])}: ${d.run === null ? "no hours known" : `${d.run.toFixed(1)} engine hours, ${(d.idle ?? 0).toFixed(1)} at idle`}${d.tons ? `, ${d.tons.toLocaleString("en-US")} tons` : ""}`}>
          {d.run === null ? <i className="none">?</i> : <i className={d.run < 1 ? "zero" : "ran"} style={{ height: `${Math.max(8, Math.min(100, d.run * 10))}%` }}>
            <b style={{ height: `${d.run ? Math.min(100, ((d.idle ?? 0) / d.run) * 100) : 0}%` }} /></i>}
        </span>
      ))}
      {crew.booked.map((job, i) => {
        const work = crew.free === null ? false : i < crew.free && job === crew.job;
        const empty = crew.free !== null && job === crew.job && i >= crew.free;
        const over = crew.free !== null && i < crew.free && job !== crew.job;
        const cls = planned(i) ? "plan" : over ? "over" : !job ? "open" : empty ? "ghost" : job !== crew.job ? "next" : work || crew.free === null ? "busy" : "next";
        return <span key={i} className={`day ${cls} ${i === 0 ? "now" : ""}`}
          title={`${short(days[i + 8])}: ${planned(i) ? `plan: ${move!.name}` : over ? "still needed for the current job, but not booked for it" : job ? `booked for ${job}${empty ? ", but there is no work left" : ""}` : "nothing booked"}`} />;
      })}
    </div>
  );
}

function Row({ crew, days, move, onSwap, busy }: { crew: CrewRow; days: string[]; move?: Move; onSwap: (a: string, b: string) => void; busy: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="crew">
      <button className="crewline" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="who"><strong>{crew.name}</strong><small>{crew.jobName ?? "No job"}{crew.state ? `, ${crew.state}` : ""}</small></span>
        <span className={`tag ${crew.waits && crew.code === "ok" ? "warn" : TONE[crew.code] ?? "good"}`}>{crew.verdict}</span>
        <Strip crew={crew} days={days} move={move} />
      </button>
      {open && <div className="why">
        {crew.why.map((w) => <p key={w}>{w}</p>)}
        {move && <p>The plan moves this crew to {move.name}.</p>}
        {crew.blocked.map((b) => <p key={b.job}><strong>{b.name}:</strong> {b.why}</p>)}
        <div className="scroll"><table>
          <thead><tr><th>Day</th><th>Engine hours</th><th>At idle</th><th>Tons logged</th></tr></thead>
          <tbody>{crew.past.map((d, i) => <tr key={i}><td>{short(days[i])}</td>
            <td>{d.run === null ? "no reading" : `${d.run.toFixed(1)}${d.span > 1 ? ` in ${d.span} days` : ""}`}</td>
            <td>{d.run === null || d.idle === null ? "" : d.idle.toFixed(1)}</td><td>{d.tons ? d.tons.toLocaleString("en-US") : "none"}</td></tr>)}</tbody>
        </table></div>
        {crew.swap && <button className="quiet" disabled={busy} onClick={() => onSwap(crew.name, crew.swap!)}>Swap the two machine records</button>}
      </div>}
    </li>
  );
}

export function CrewBoard({ board, onSwap, busy }: { board: Board; onSwap: (a: string, b: string) => void; busy: boolean }) {
  const calm = (c: CrewRow) => ["ok", "moving"].includes(c.code) && !c.waits;
  const wrong = board.crews.filter((c) => !calm(c)), fine = board.crews.filter(calm);
  const order = ["finished", "stopped", "no-operator", "late", "early", "free", "past", "elsewhere", "swapped", "unknown", "ok", "moving"];
  wrong.sort((a, b) => order.indexOf(a.code) - order.indexOf(b.code));
  const rows = (list: CrewRow[]) => <ul>{list.map((c) => (
    <Row key={c.name} crew={c} days={board.days} move={board.moves.find((m) => m.crew === c.name)} onSwap={onSwap} busy={busy} />))}</ul>;
  const head = (
    <div className="crewline heads" aria-hidden="true">
      <span /><span />
      <div className="strip">{board.days.map((d, i) => <span key={d} className={i === 8 ? "today" : ""}>{letter(d)}<br />{dayNumber(d)}</span>)}</div>
    </div>
  );
  return (
    <section className="board">
      <h2>What the calendar says, and what the machines say</h2>
      <ul className="legend">
        <li><i className="k ran" />Engine hours</li><li><i className="k idle" />of these at idle</li><li><i className="k busy" />Booked, work left</li>
        <li><i className="k ghost" />Booked, no work left</li><li><i className="k over" />Work left, not booked</li><li><i className="k next" />Next booking</li><li><i className="k plan" />Proposed move</li>
      </ul>
      <h3>{wrong.length ? `Look at these (${wrong.length})` : "No crew needs a look"}</h3>
      {wrong.length > 0 && <>{head}{rows(wrong)}</>}
      <h3>On plan ({fine.length})</h3>
      {fine.length > 0 && <>{head}{rows(fine)}</>}
      <p className="note">Press a crew for the reasons and the values of each day.</p>
    </section>
  );
}
