import type { CalendarMode } from "../server/calendar";
import type { Ops } from "../server/ops";
import { api } from "./api";
import { usePoll } from "./usePoll";

type Snapshot = ReturnType<Ops["snapshot"]> & { calendar: { mode: CalendarMode; breakerOpen: boolean } };

export function Operations() {
  const { data, reload } = usePoll<Snapshot>("/api/ops");
  if (!data) return null;
  return (
    <>
      <div className="card">
        <h2>Outage drill: agent calendar</h2>
        <div className="row">
          {(["healthy", "slow", "down"] as const).map((mode) => (
            <button
              key={mode}
              className={data.calendar.mode === mode ? "on" : ""}
              onClick={async () => {
                await api("/api/drill/calendar", { mode });
                reload();
              }}
            >
              {mode === "healthy" ? "Healthy" : mode === "slow" ? "Make it slow" : "Take it down"}
            </button>
          ))}
        </div>
        {data.calendar.breakerOpen && <p className="note">Calls are paused for a few seconds after repeated failures.</p>}
      </div>
      {data.alerts.length ? (
        data.alerts.map((a) => (
          <div key={a.name} className="alert">
            <b>{a.name}.</b> {a.detail} <span className="note">{a.action}</span>
          </div>
        ))
      ) : (
        <div className="ok">No alerts.</div>
      )}
      <div className="card">
        <h2>
          Last 5 minutes: {data.requests} requests, {data.errorRate}% server errors
        </h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Route</th>
                <th>Requests</th>
                <th>p50 ms</th>
                <th>p95 ms</th>
              </tr>
            </thead>
            <tbody>
              {data.routes.map((r) => (
                <tr key={r.route}>
                  <td>{r.route}</td>
                  <td>{r.count}</td>
                  <td>{r.p50}</td>
                  <td>{r.p95}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="card">
        <h2>Log</h2>
        <div className="scroll">
          <table className="log">
            <tbody>
              {data.lines.map((l, i) => (
                <tr key={l.at + i}>
                  <td>{l.at.slice(11, 19)}</td>
                  <td>{l.level}</td>
                  <td>{l.requestId}</td>
                  <td>{l.event}</td>
                  <td>{l.route ? `${l.route} ${l.status} ${l.ms}ms` : l.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
