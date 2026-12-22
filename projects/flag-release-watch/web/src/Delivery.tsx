import { useEffect, useState } from "react";
import type { FleetState } from "../../src/types";

function useStreamVersion() {
  const [seen, setSeen] = useState<{ version: number; live: boolean }>({ version: 0, live: false });
  useEffect(() => {
    const source = new EventSource("/api/stream");
    const apply = (e: MessageEvent) => setSeen({ version: JSON.parse(e.data).version, live: true });
    source.addEventListener("snapshot", apply);
    source.addEventListener("change", apply);
    source.onopen = () => setSeen((s) => ({ ...s, live: true }));
    source.onerror = () => setSeen((s) => ({ ...s, live: false }));
    return () => source.close();
  }, []);
  return seen;
}

const ms = (v: number | null) => (v === null ? "-" : `${v} ms`);

export function Delivery({ fleet, version, cut }: { fleet: FleetState; version: number; cut: () => void }) {
  const mine = useStreamVersion();
  return (
    <section className="panel">
      <h2>Did every app get the change?</h2>
      <p>
        {fleet.total} simulated SDK clients hold an open stream to this server. A client that drops reconnects, says which
        change it saw last and gets only what it missed.
      </p>
      <p className="counts">
        <strong data-testid="connected">{fleet.connected} of {fleet.total}</strong> connected ·{" "}
        <strong data-testid="current">{fleet.current} of {fleet.total}</strong> on the latest version ({version}) · this
        browser has version {mine.version} {mine.live ? "(live)" : "(reconnecting)"}
      </p>
      <button onClick={cut}>Cut 10 clients off for 6 seconds</button>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Change</th><th>Received</th><th>Median</th><th>Slowest</th><th>Caught up after reconnect</th></tr>
          </thead>
          <tbody>
            {fleet.deliveries.map((d) => (
              <tr key={d.version}>
                <th>{d.version}. {d.change}</th>
                <td>{d.received} of {fleet.total}</td>
                <td>{ms(d.medianMs)}</td>
                <td>{ms(d.slowestMs)}</td>
                <td>{d.afterReconnect}</td>
              </tr>
            ))}
            {!fleet.deliveries.length && <tr><td colSpan={5}>No changes yet. Turn a flag off or move a rollout slider.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="note">Times are inside one server, so they show the mechanism, not delivery around the world.</p>
    </section>
  );
}
