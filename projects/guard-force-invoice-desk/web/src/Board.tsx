import type { Finding, Review, Seg } from "./types";
import { days, hours, place, STATES, when } from "./view";

type Props = { review: Review; current?: Finding; onPick: (post: string, seg: Seg) => void };

export default function Board({ review: r, current, onPick }: Props) {
  const [from, to] = r.period;
  const cols = days(from, to);
  return (
    <section>
      <div className="row between">
        <h2>Who stood each post</h2>
        <ul className="legend">{Object.entries(STATES).map(([k, v]) => <li key={k}><i className={`seg ${k}`} />{v}</li>)}</ul>
      </div>
      <p className="small swipe">Swipe the chart sideways to see the whole week.</p>
      <div className="scroll">
        <div className="board">
          <div className="line head"><span>Post</span>
            <div className="track">{cols.map((d) => <span key={d.at} style={place(d.at, d.at + 1440, from, to)}>{d.label}</span>)}</div>
            <span>Short</span></div>
          {r.posts.map((p) => {
            const bad = p.open + p.unqualified;
            return <div className="line" key={p.code}>
              <span><b>{p.name}</b><small>{p.site}{p.critical && ", critical"}</small></span>
              <div className="track">
                {cols.slice(1).map((d) => <i key={d.at} className="grid" style={{ left: place(d.at, d.at, from, to).left }} />)}
                {p.segments.map((s) => {
                  const label = `${p.name}: ${STATES[s[2]]}, ${when(s[0])} to ${when(s[1])}`;
                  const style = place(s[0], s[1], from, to);
                  return s[2] === "covered" ? <i key={s[0]} className="seg covered" style={style} title={label} />
                    : <button key={s[0]} className={`seg ${s[2]}`} style={style} title={label} aria-label={label} onClick={() => onPick(p.code, s)} />;
                })}
                {current?.post === p.code && <i className="mark" style={place(current.lanes.from, current.lanes.to, from, to)} />}
              </div>
              <span>{bad ? hours(bad) : "None"}{p.unproven > 0 && <small>{hours(p.unproven)} unproven</small>}</span>
            </div>;
          })}
        </div>
      </div>
      <p className="small">Fill rate {r.cover.fill.toFixed(2)}% of {hours(r.cover.ordered)} ordered. Hours without proof count as filled until you decide. Press a colored block to see why.</p>
    </section>
  );
}
