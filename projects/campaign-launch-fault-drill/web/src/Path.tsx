import type { Event, Failure } from "./types";

const W = 90, H = 46;
const mid = (lane: number) => W * lane + W / 2;

function Arrows({ e, lanes }: { e: Event; lanes: string[] }) {
  const to = mid(lanes.indexOf(e.team)), from = mid(0), half = (from + to) / 2;
  const cross = (x: number, y: number) => <path d={`M${x - 5} ${y - 5}l10 10M${x + 5} ${y - 5}l-10 10`} className="cross" />;
  const head = (x: number, y: number, back: boolean) => <path d={back ? `M${x + 7} ${y - 4}l-7 4l7 4` : `M${x - 7} ${y - 4}l7 4l-7 4`} className="head" />;
  const arrives = !["dropped", "slow", "stuck"].includes(e.kind);
  const n = e.holds.length, bad = e.kind === "stuck" || e.holds.some((h) => h.bad);
  return (
    <svg width={W * lanes.length} height={H} className={`arrows ${e.kind}`} aria-hidden="true">
      {e.kind !== "stuck" && <><path d={`M${from} 15H${arrives ? to - 10 : half}`} className="go" />{arrives ? head(to - 10, 15, false) : cross(half + 8, 15)}</>}
      {["call", "cancel", "refused"].includes(e.kind) && <><path d={`M${to - 10} 32H${from}`} className="back" />{head(from, 32, true)}</>}
      {e.kind === "lost" && <><path d={`M${to - 10} 32H${half + 10}`} className="back" />{cross(half, 32)}</>}
      {e.kind === "crash" && cross(from, 32)}
      {n > 0 && <><circle cx={to + 8} cy={H / 2} r="11" className={bad ? "many" : "one"} /><text x={to + 8} y={H / 2 + 5} textAnchor="middle">{n}</text></>}
    </svg>
  );
}

export function Path({ f, lanes }: { f: Failure; lanes: string[] }) {
  return (
    <div className="scroll" tabIndex={0} role="group" aria-label="The path, step by step">
      <div className="path" style={{ "--lanes": `${W * lanes.length}px` } as React.CSSProperties}>
        <div className="names"><span /><div>{lanes.map((l) => <b key={l} style={{ width: W }}>{l}</b>)}</div></div>
        <ol>
          {f.events.map((e, n) => (
            <li key={n} className={e.fault ? "fault" : ""}>
              <p>{e.fault && <em>Fault</em>}{e.text}{e.path && <code>{e.path}</code>}</p>
              <div className="lanes" style={{ backgroundSize: `${W}px 100%` }}><Arrows e={e} lanes={lanes} /></div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
