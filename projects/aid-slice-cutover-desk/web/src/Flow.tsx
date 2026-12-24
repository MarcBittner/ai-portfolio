import type { Act } from "./App";
import type { SliceState } from "./types";

export function Flow({ state, busy, act }: { state: SliceState; busy: boolean; act: Act }) {
  const onNew = state.owner === "new";
  const { relay } = state;
  return (
    <section className="flow" aria-label="Where a write goes">
      <div className="node">
        <strong>Colleges</strong>
        <span>call one address, before and after</span>
      </div>
      <div className="arrow">facade sends writes to the {onNew ? "new service" : "old system"}</div>
      <div className="pair">
        <div className={onNew ? "node" : "node owner"}>
          <strong>Old system, DB2</strong>
          <span>{onNew ? "Copy, read by the payment run" : "Owns the writes"}</span>
        </div>
        <div className={relay.up ? "relay" : "relay down"}>
          <span>
            Relay {relay.up ? "running" : "stopped"}, {onNew ? "new to old" : "old to new"}
          </span>
          <span>{relay.waiting} waiting, {relay.parked} parked</span>
          {!relay.up && (
            <button disabled={busy} onClick={() => act("POST", "/api/relay/restart", undefined, { role: "release-lead" }, "The relay is running and has delivered what was waiting.")}>
              Restart the relay
            </button>
          )}
        </div>
        <div className={onNew ? "node owner" : "node"}>
          <strong>New service, SQL Server</strong>
          <span>{onNew ? "Owns the writes" : "Copy, answers are only compared"}</span>
        </div>
      </div>
    </section>
  );
}
