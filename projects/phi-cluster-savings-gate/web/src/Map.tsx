import { useState } from "react";
import type { Workload } from "./engine/model";
import { cores } from "./engine/quantity";
import type { Evaluation } from "./engine/plan";
import type { Slot } from "./engine/schedule";

const kindOf = (w: Workload) => (w.critical ? "critical" : "other");

function Bar({ slot, state }: { slot: Slot; state?: "gone" | "new" }) {
  const { node } = slot;
  const system = slot.cpu - slot.pods.reduce((n, p) => n + p.w.cpu, 0);
  const groups = [...new Set(slot.pods.map((p) => p.w))].map((w) => ({ w, n: slot.pods.filter((p) => p.w === w).length }))
    .sort((a, b) => Number(b.w.critical) - Number(a.w.critical) || a.w.key.localeCompare(b.w.key));
  return (
    <div className={`node ${state ?? ""}`}>
      <div className="node-name"><span>{node.name}</span><span>{state === "gone" ? "lost" : state === "new" ? "added" : `${cores(node.cpu - slot.cpu)} free`}</span></div>
      <div className="bar">
        {system > 0 && <i className="seg system" style={{ width: `${(system / node.cpu) * 100}%` }} title={`Agents on every node: ${cores(system)}`} />}
        {groups.map(({ w, n }) => (
          <i key={w.key} className={`seg ${kindOf(w)}`} style={{ width: `${((n * w.cpu) / node.cpu) * 100}%` }}
            title={`${w.key}: ${n} ${n === 1 ? "pod" : "pods"} at ${cores(w.cpu)}`} />
        ))}
      </div>
    </div>
  );
}

export function ClusterMap({ e }: { e: Evaluation }) {
  const firstFailure = e.losses.find((l) => l.short.length)?.name ?? null;
  const [chosen, setChosen] = useState<string | null | undefined>(undefined);
  const name = chosen === undefined ? firstFailure : chosen;
  const loss = e.losses.find((l) => l.name === name) ?? null;
  const slots = loss ? loss.slots : e.after.slots;
  const lost = loss ? e.after.slots.filter((s) => loss.gone.includes(s.node.name)) : [];
  const zones = [...new Set([...e.before.slots, ...e.after.slots].map((s) => s.node.zone))].sort();
  const critical = e.after.workloads.filter((w) => w.critical);
  const phiFirst = (a: Slot, b: Slot) => a.node.type.localeCompare(b.node.type) * -1 || a.node.name.localeCompare(b.node.name);

  return (
    <section className="card">
      <h2>{loss ? (loss.kind === "zone" ? `Cluster after the ticked changes, with zone ${loss.name} lost` : "Cluster after the ticked changes, with Spot reclaimed") : "Cluster after the ticked changes"}</h2>
      <div className="row drills" role="group" aria-label="Failure drill">
        <button aria-pressed={!loss} onClick={() => setChosen(null)}>All zones up</button>
        {e.losses.map((l) => (
          <button key={l.name} aria-pressed={l === loss} onClick={() => setChosen(l.name)}>
            {l.kind === "zone" ? `Lose ${l.name}` : "Reclaim Spot"} {l.short.length ? <b className="bad">✕ fails</b> : <b className="good">✓ holds</b>}
          </button>
        ))}
      </div>
      <p className="legend"><span><i className="seg critical" /> critical workloads</span><span><i className="seg other" /> batch and internal</span><span><i className="seg system" /> node agents</span><span><i className="seg free" /> free CPU</span></p>
      <div className="zones">
        {zones.map((z) => (
          <div key={z} className="zone">
            <h3>{z}</h3>
            {slots.filter((s) => s.node.zone === z).sort(phiFirst).map((s) => <Bar key={s.node.name} slot={s} state={e.added.includes(s.node.name) ? "new" : undefined} />)}
            {lost.filter((s) => s.node.zone === z).sort(phiFirst).map((s) => <Bar key={s.node.name} slot={s} state="gone" />)}
            {e.before.slots.filter((s) => s.node.zone === z && e.removed.includes(s.node.name)).map((s) => (
              <div key={s.node.name} className="node removed"><div className="node-name"><span>{s.node.name}</span><span>removed</span></div></div>
            ))}
          </div>
        ))}
      </div>
      {loss && (
        <>
          <div className="scroll">
            <table className="stay">
              <thead><tr><th>Critical workload</th><th className="num">Pods before</th><th className="num">Must stay up</th><th className="num">Stay up at worst</th><th /></tr></thead>
              <tbody>
                {critical.map((w) => {
                  const up = loss.fewest.get(w.key)!;
                  return (
                    <tr key={w.key}>
                      <td>{w.key}</td><td className="num">{w.replicas}</td><td className="num">{w.needed}</td><td className="num">{up}</td>
                      <td>{up < w.needed ? <b className="bad">✕ {w.needed - up} short</b> : <b className="good">✓ enough</b>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="note">No new node is assumed, because everyone asks for capacity when a zone fails. {loss.paused.length > 0 && `${loss.paused.length} batch or internal pods wait until the capacity is back. `}{loss.down.length > 0 && "Pods of equal priority compete for the room that is left, so each workload is shown at its unluckiest."}</p>
        </>
      )}
    </section>
  );
}
