import type { Report } from "./types";
import { lanes, some, tallest } from "./view";

export function Timeline({ r }: { r: Report }) {
  const top = tallest(r.days);
  const at = (from: number, to: number) => ({ left: `${((from - 1) / 28) * 100}%`, width: `${((to - from + 1) / 28) * 100}%` });
  return (
    <section className="timeline" aria-label="The plan over four weeks">
      <div className="lane weeks"><span /><div>{[1, 8, 15, 22].map((d) => <i key={d} style={at(d, d + 6)}>{r.days[d - 1].name}</i>)}</div></div>
      {lanes(r).map((l) => (
        <div className="lane" key={l.name}><span>{l.name}</span>
          <div className="track">{l.bars.map((b) => (
            <b key={b.from} className={b.tone} style={at(b.from, b.to)} title={`${r.days[b.from - 1].name} to ${r.days[b.to - 1].name}`}>{b.text}</b>))}</div></div>
      ))}
      <div className="lane"><span>Pharmacy file</span>
        <div className="track">{r.days.filter((d) => d.file).map((d) => (
          <b key={d.day} className={d.file === "resent" ? "file twice" : "file"} style={at(d.day, d.day)} title={`${d.name}: ${d.file === "resent" ? "sent twice" : "one file"}`}>{d.file === "resent" ? "2x" : ""}</b>))}</div></div>
      <div className="lane tall"><span>Wrong answers a day<small><i className="k move" /> because of the move<br /><i className="k old" /> old faults</small></span>
        <div className="bars" role="img" aria-label={`Wrong answers a day, at most ${top}`}>
          <em>{top > 1 ? top : ""}</em>
          {r.days.map((d) => (
            <div key={d.day} title={`${d.name}: ${d.move} because of the move, ${d.old} from old faults, of ${some(d.asked, "answer")}`}>
              <i className="move" style={{ height: `${(d.move / top) * 100}%` }} /><i className="old" style={{ height: `${(d.old / top) * 100}%` }} />
            </div>))}
        </div></div>
    </section>
  );
}
