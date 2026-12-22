import { useEffect, useState } from "react";
import type { Problem } from "../../src/boundaries.js";
import type { Module } from "../../src/monolith.js";
import { call } from "./api.js";

interface Monolith { modules: Module[]; defaultPlan: Record<string, string>; order: { module: string; name: string; cost: number; problems: number }[] }
const SERVICES = ["Monolith", "Bug service", "Tester service", "Cycle service", "Payout service"];
const KINDS = { "shared-transaction": "One transaction spans services", "foreign-write": "Writes another service's table", "cross-join": "Joins across services" };

export function Boundaries() {
  const [data, setData] = useState<Monolith>();
  const [plan, setPlan] = useState<Record<string, string>>();
  const [result, setResult] = useState<{ problems: Problem[]; record: string }>();

  useEffect(() => {
    void call<Monolith>("/api/monolith").then((d) => {
      setData(d);
      setPlan(d.defaultPlan);
    });
  }, []);
  useEffect(() => {
    if (plan) void call<{ problems: Problem[]; record: string }>("/api/boundaries", { plan }).then(setResult);
  }, [plan]);
  if (!data || !plan || !result) return <p>Loading…</p>;

  return (
    <>
      <div className="grid">
        <div className="card">
          <h2>Who owns what</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Module</th><th>Tables</th><th>Runs in</th></tr></thead>
              <tbody>{data.modules.map((m) => (
                <tr key={m.id}>
                  <td>{m.name}</td><td><code>{m.tables.join(", ")}</code></td>
                  <td><select aria-label={`Service for ${m.name}`} value={plan[m.id]} onChange={(e) => setPlan({ ...plan, [m.id]: e.target.value })}>{SERVICES.map((s) => <option key={s}>{s}</option>)}</select></td>
                </tr>))}</tbody>
            </table>
          </div>
        </div>
        <div className="card">
          <h2>What to extract first</h2>
          <p className="muted">Cost of moving one module out alone, counted from its SQL. Lower is easier.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Module</th><th>Couplings</th><th>Cost</th></tr></thead>
              <tbody>{data.order.map((o) => <tr key={o.module}><td>{o.name}</td><td>{o.problems}</td><td><meter min={0} max={30} value={o.cost} /> {o.cost}</td></tr>)}</tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="card">
        <h2 role="status">{result.problems.length} things break with this split</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Operation</th><th>Problem</th><th>Tables</th><th>Pattern to apply</th></tr></thead>
            <tbody>{result.problems.map((p, i) => (
              <tr key={i}><td>{p.operation}</td><td><span className={`tag ${p.kind}`}>{KINDS[p.kind]}</span></td><td><code>{p.tables.join(", ")}</code></td><td>{p.fix}</td></tr>))}</tbody>
          </table>
        </div>
        <details><summary>Decision record for this split</summary><pre>{result.record}</pre></details>
      </div>
    </>
  );
}
