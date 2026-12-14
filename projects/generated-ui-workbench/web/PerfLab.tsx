import { useLayoutEffect, useRef, useState } from "react";
import { Row } from "./components/ui";
import { visibleRange } from "./core/window";

const TOTAL = 5000;
const H = 28;
const VIEW = 280;

export function PerfLab() {
  const [mode, setMode] = useState<"naive" | "windowed">("naive");
  const [scroll, setScroll] = useState(0);
  const [stats, setStats] = useState<Record<string, { ms: number; nodes: number }>>({});
  const host = useRef<HTMLDivElement>(null);
  const started = useRef(0);
  started.current = performance.now();
  const { first, last } = mode === "windowed" ? visibleRange(scroll, H, VIEW, TOTAL) : { first: 0, last: TOTAL };

  useLayoutEffect(() => {
    const nodes = host.current?.querySelectorAll(".perf-row").length ?? 0;
    setStats((s) => ({ ...s, [mode]: { ms: Math.round((performance.now() - started.current) * 10) / 10, nodes } }));
  }, [mode]);

  const rows = [];
  for (let i = first; i < last; i++) rows.push(<Row key={i} i={i} />);

  return (
    <div className="panel">
      <h3>Large list: render everything vs window it</h3>
      <p className="muted">{TOTAL.toLocaleString()} rows. The measurement is the time React takes to render and commit the list for the mode just selected, and the number of row elements left in the DOM.</p>
      <div className="row">
        <button className={mode === "naive" ? "tab on" : "tab"} onClick={() => setMode("naive")}>Render all rows</button>
        <button className={mode === "windowed" ? "tab on" : "tab"} onClick={() => setMode("windowed")}>Windowed</button>
      </div>
      <table className="stat">
        <thead><tr><th>Mode</th><th>Commit time</th><th>Row elements in DOM</th></tr></thead>
        <tbody>
          {(["naive", "windowed"] as const).map((m) => (
            <tr key={m} data-testid={`perf-${m}`}>
              <td>{m === "naive" ? "Render all rows" : "Windowed"}</td>
              <td>{stats[m] ? `${stats[m]!.ms} ms` : "not run"}</td>
              <td>{stats[m] ? stats[m]!.nodes.toLocaleString() : "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
        <div
          ref={host}
          className="perf-scroll"
          style={{ height: VIEW, overflow: "auto" }}
          onScroll={(e) => mode === "windowed" && setScroll(e.currentTarget.scrollTop)}
        >
          <div style={{ height: mode === "windowed" ? TOTAL * H : undefined, position: "relative" }}>
            <div style={mode === "windowed" ? { position: "absolute", top: first * H, left: 0, right: 0 } : undefined}>{rows}</div>
          </div>
        </div>
    </div>
  );
}
