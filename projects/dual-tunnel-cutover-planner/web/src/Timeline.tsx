import type { Analysis } from "./types";
import { clip, horizon, label, later, planLanes, tone } from "./view";

export function Timeline({ a, mode, setMode }: { a: Analysis; mode: "submitted" | "planned"; setMode: (m: "submitted" | "planned") => void }) {
  const planned = mode === "planned";
  const marks = planned
    ? a.plan.steps.map((s) => ({ at: s.at, device: s.device, clock: s.clock, applied: true }))
    : a.submitted.pastes;
  const end = horizon(a.window, marks);
  const lanes = planned ? planLanes(a, end) : a.submitted.lanes;
  const x = (t: number) => `${(100 * t) / end}%`;
  const after = planned ? [] : later(lanes, end);
  const refused = marks.filter((m) => !m.applied).length;

  return (
    <section aria-labelledby="h-time">
      <div className="row between">
        <h2 id="h-time">Who still has a path, minute by minute</h2>
        <div className="tabs" role="group" aria-label="Order shown">
          <button aria-pressed={!planned} onClick={() => setMode("submitted")}>As submitted</button>
          <button aria-pressed={planned} onClick={() => setMode("planned")}>Planned order</button>
        </div>
      </div>
      <p className="note">
        {planned
          ? "Each step clears and proves its tunnels before the next one, so a fault shows at once. The short gap while a cleared tunnel renegotiates is not drawn."
          : "Nobody clears a tunnel here. A running tunnel keeps its old keys after an edit, and drops when they expire. Times are the latest possible."}
      </p>
      {planned && a.findings.some((f) => f.severity === "stop") &&
        <p className="note"><b>Not ready to run:</b> the faults listed below are still in the package.</p>}
      <div className="lanes">
        <div className="lane marks">
          <span className="who">Pastes</span>
          <div className="track">
            {marks.map((m, i) => (
              <span key={i} className={`mark ${m.applied ? "" : "refused"}`} style={{ left: x(m.at) }}
                title={`${m.clock} ${m.device}${m.applied ? "" : ": cannot be reached"}`}>{m.applied ? "▾" : "✕"}</span>
            ))}
            <span className="close" style={{ left: x(a.window), transform: `translateX(${a.window / end > 0.75 ? -100 : a.window / end < 0.15 ? 0 : -50}%)` }}>closes {a.window_end}</span>
          </div>
        </div>
        {lanes.map((l) => {
          const full = a.sites.find((s) => s.site === l.site)!.full;
          return (
            <div className="lane" key={l.site}>
              <span className="who">{l.site}</span>
              <div className="track">
                {clip(l.segments, end).map((s, i) => (
                  <span key={i} className={`seg ${tone(s.paths, full, s.leak)}`} style={{ left: x(s.from), width: x(s.to - s.from) }}
                    title={`${s.clock} ${label(s.paths, s.leak)}. ${s.why}`}>
                    {(s.to - s.from) / end > 0.1 && <>{i > 0 && s.clock ? `${s.clock.split(" ")[0]} ` : ""}{label(s.paths, s.leak)}</>}
                  </span>
                ))}
                <span className="edge" style={{ left: x(a.window) }} />
              </div>
            </div>
          );
        })}
      </div>
      <p className="legend">
        <span className="up">every path up</span><span className="less">a path lost</span>
        <span className="dark">dark</span><span className="leak">one layer exposed</span>
      </p>
      {refused > 0 && <p className="note"><b>✕ {refused} pastes cannot be made.</b> The gateway is managed through the tunnel that just died.</p>}
      {!planned && lanes.some((l) => l.segments.some((s) => s.leak)) &&
        <p className="note"><b>One layer exposed:</b> inner packets follow the default route and leave on the black circuit without the outer tunnel.</p>}
      {after.length > 0 && (
        <p className="note"><b>After the clock above ends:</b> {after.map((e) => `${e.site} ${label(e.paths, false)} from ${e.clock}`).join("; ")}.</p>
      )}
    </section>
  );
}
