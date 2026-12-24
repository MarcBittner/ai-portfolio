import { useState } from "react";
import { clock, short, span, WORDS, type Result, type Step } from "./lib";

type Bar = { from: number; to: number; look: string; text: string };

function bars(s: Step, start: string): Bar[] {
  const at = (t: number) => clock(start, t);
  if (s.drained === null) {
    if (s.settled <= s.start) return [];
    return [{ from: s.start, to: s.settled, look: "hang", text: `${s.node}: drain hangs from ${at(s.start)}, given up at ${at(s.settled)}` }];
  }
  const out: Bar[] = [{ from: s.start, to: s.drained, look: "drain", text: `${s.node}: drain, ${at(s.start)} to ${at(s.drained)}` }];
  if (s.back === null) {
    out.push({ from: s.drained, to: s.settled, look: "hang", text: `${s.node}: did not come back, declared lost at ${at(s.settled)}` });
    return out;
  }
  out.push({ from: s.drained, to: s.back, look: "patch", text: `${s.node}: patch and reboot, ${at(s.drained)} to ${at(s.back)}` });
  if (s.settled > s.back) out.push({ from: s.back, to: s.settled, look: "settle", text: `${s.node}: services catch up until ${at(s.settled)}` });
  return out;
}

export function Timeline({ result, steps, start, selected, onSelect, asPlanned }: {
  result: Result; steps: Step[]; start: string; selected: string; onSelect: (node: string) => void; asPlanned: boolean;
}) {
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);
  const total = Math.max(result.length, result.steps.at(-1)?.settled ?? 0, result.end);
  const pct = (t: number) => `${(100 * t) / total}%`;
  const every = total > 8 * 3600 ? 7200 : total > 4 * 3600 ? 3600 : 1800;
  const ticks = Array.from({ length: Math.floor(total / every) + 1 }, (_, i) => i * every);
  const show = (text: string) => (e: React.PointerEvent) => setTip({ x: Math.min(e.clientX + 12, window.innerWidth - 270), y: e.clientY + 14, text });
  const [all, setAll] = useState(false);
  const moved = result.services.filter((s) => s.segments.length || s.stopped);
  const shown = all ? moved : moved.filter((s) => s.down || s.stopped);
  const bar = (b: Bar, i: number) => (
    <span key={i} className={`bar ${b.look}`} style={{ left: pct(b.from), width: pct(b.to - b.from) }}
      onPointerMove={show(b.text)} onPointerLeave={() => setTip(null)} />
  );
  return (
    <div className="scroll">
      <div className="timeline">
        <div className="lane axis"><span /><div className="track">
          {ticks.map((t) => <span key={t} className={`tick ${(t / every) % 2 ? "odd" : ""}`} style={{ left: pct(t) }}>{clock(start, t)}</span>)}
        </div></div>
        {steps.map((s) => (
          <div key={s.node} className={`lane node ${s.node === selected ? "on" : ""}`}>
            <button className="name" onClick={() => onSelect(s.node)} aria-pressed={s.node === selected}>
              <b>{s.node}</b>
              <span className={`state ${s.state !== "patched" ? "bad" : ""}`}>
                {s.done === "back" || s.done === "returned" ? "done" : s.state === "patched" ? "✓ patched" : `✕ ${WORDS[s.state]}`}
              </span>
            </button>
            <div className="track" onClick={() => onSelect(s.node)}>
              {bars(s, start).map(bar)}
            </div>
          </div>
        ))}
        {asPlanned && result.held.length > 0 && (
          <div className="lane"><span className="name muted">Not tonight</span><div className="track plain">{result.held.join(", ")}</div></div>
        )}
        {!asPlanned && <>
          <div className="lane divide"><span className="name muted">Services</span><div className="track plain" /></div>
          {shown.map((s) => {
            const over = s.down > s.agreed * 60;
            return (
              <div key={s.id} className="lane service">
                <span className="name"><b>{short(s.id)}</b>
                  <span className={`state ${over && !s.stopped ? "bad" : ""}`}>
                    {s.stopped ? "stopped" : s.down ? `${over ? "✕ " : ""}${span(s.down)} down, ${s.agreed} min agreed` : `${s.lowest} of ${s.ready} up`}
                  </span></span>
                <div className="track">
                  {s.stopped && <span className="bar low" style={{ left: 0, width: "100%" }} onPointerMove={show(`${short(s.id)} is stopped for the window`)} onPointerLeave={() => setTip(null)} />}
                  {s.segments.map((g, i) => bar({ from: g.from, to: g.to, look: g.state === "low" ? "low" : over ? "down over" : "down",
                    text: `${short(s.id)}: ${g.state === "low" ? "fewer copies" : "no copy running"}, ${clock(start, g.from)} to ${clock(start, g.to)}` }, i))}
                </div>
              </div>
            );
          })}
          {moved.length > shown.length && <button className="more" onClick={() => setAll(true)}>
            Show {moved.length - shown.length} services that keep running on fewer copies</button>}
        </>}
        <div className="marks" aria-hidden="true">
          <span className="limit" style={{ left: pct(result.limit) }}><i>latest finish {clock(start, result.limit)}</i></span>
          <span className="close" style={{ left: pct(result.length) }} />
        </div>
      </div>
      {tip && <div className="tip" style={{ left: tip.x, top: tip.y }}>{tip.text}</div>}
    </div>
  );
}
