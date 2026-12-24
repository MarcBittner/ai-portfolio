import { useState } from "react";
import { send } from "../lib/run";
import { planRows } from "../lib/text";
import type { Plan } from "../lib/types";
import { copy } from "./finding";

const DRAWN = 40;

function Graph({ plan }: { plan: Plan }) {
  const pairs = new Map<string, { from: string; to: string; guess: boolean }>();
  for (const e of plan.graph.edges) {
    const key = `${e.from} ${e.to}`;
    const guess = e.how === "guess" && (pairs.get(key)?.guess ?? true);
    pairs.set(key, { from: e.from, to: e.to, guess });
  }
  const givers = plan.ops.filter((o) => plan.graph.edges.some((e) => e.from === o.id)).slice(0, DRAWN);
  const users = plan.ops.filter((o) => plan.graph.edges.some((e) => e.to === o.id)).slice(0, DRAWN);
  if (!givers.length) return null;
  const row = 30, width = 760;
  const height = Math.max(givers.length, users.length) * row + 34;
  const y = (i: number, n: number) => 40 + (i + 0.5) * ((height - 34) / n);
  const at = (list: typeof givers, id: string) => list.findIndex((o) => o.id === id);
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${width} ${height + 10}`} width={width} height={height + 10} role="img" aria-label="Which call gives a value to which later call. The table below has the same content.">
        <text x="250" y="16" textAnchor="end" className="axis">gives a value</text>
        <text x="510" y="16" className="axis">needs a value</text>
        {[...pairs.values()].map((p) => {
          const a = at(givers, p.from), b = at(users, p.to);
          if (a < 0 || b < 0) return null;
          const y1 = y(a, givers.length), y2 = y(b, users.length);
          return <path key={`${p.from} ${p.to}`} d={`M262 ${y1} C 380 ${y1}, 380 ${y2}, 498 ${y2}`} className={p.guess ? "edge guess" : "edge"} />;
        })}
        {givers.map((o, i) => <text key={o.id} x="250" y={y(i, givers.length) + 4} textAnchor="end">{o.id.slice(0, 32)}</text>)}
        {users.map((o, i) => <text key={o.id} x="510" y={y(i, users.length) + 4}>{o.id.slice(0, 32)}</text>)}
      </svg>
    </div>
  );
}

export function PlanBox({ text, setText, plan, setPlan }: { text: string; setText: (t: string) => void; plan: Plan | null; setPlan: (p: Plan) => void }) {
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const show = async () => {
    setBusy(true);
    setError("");
    try {
      setPlan((await send("/api/plan", text)) as unknown as Plan);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The file could not be read.");
    }
    setBusy(false);
  };
  const rows = plan ? planRows(plan) : [];
  const names = new Map(plan?.ops.map((o) => [o.id, o.summary || o.id]));
  const without = plan?.without_rule ?? [];
  return (
    <section className="card" id="plan">
      <h2>Your own API</h2>
      <p>
        Paste an OpenAPI 3 file and see the plan. This page only reads the text. It calls no address in it and keeps nothing.
        To attack your own test copy, run the command on your machine.
      </p>
      <label htmlFor="api">OpenAPI file (YAML or JSON, up to 2 MB)</label>
      <textarea id="api" rows={10} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="actions">
        <button type="button" className="main" disabled={busy || !text.trim()} onClick={show}>Show the plan</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {plan && (
        <div>
          <h3>{plan.title}: which call feeds which</h3>
          <p className="small">A dashed line is a guess from names. The attacker tries it and keeps it only if it works.{plan.ops.length > DRAWN && ` The drawing shows the first ${DRAWN} calls on each side.`}</p>
          <Graph plan={plan} />
          <div className="scroll tall">
            <table>
              <thead><tr><th>Call</th><th>needs</th><th>which comes from</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={`${r.to} ${r.input}`}>
                    <td>{names.get(r.to)}</td>
                    <td><code>{r.input}</code></td>
                    <td>{r.from.map((f, i) => <span key={i} className="source">{names.get(f.call)} <code>{f.output}</code>{f.guess && <em> guess</em>}</span>)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {plan.graph.open.length > 0 && <p>No call gives these values. Add an example to the file: {plan.graph.open.map((m) => `${m.input.slice(m.input.indexOf(":") + 1)} for ${names.get(m.call) ?? m.call}`).join(", ")}.</p>}
          {plan.notes?.map((n) => <p key={n} className="small">Note: {n}</p>)}
          <h3>Calls without a rule</h3>
          <p>{without.length ? without.map((id) => names.get(id) ?? id).join(", ") : "Every call has a rule."}</p>
          <h3>Rules file</h3>
          <p className="small">For your own file this is a starting point. A person has to say what must never happen.</p>
          <div className="code">
            <div className="line">
              <button type="button" onClick={async () => setNote((await copy(plan.starter)) ? "Copied." : "Your browser did not allow the copy. Select the text below.")}>Copy the rules file</button>
              <span className="small" role="status">{note}</span>
            </div>
            <pre>{plan.starter}</pre>
          </div>
          <h3>Then, on your machine</h3>
          <div className="code"><pre>{"cpa run --openapi api.yaml --rules rules.yaml --actors actors.yaml \\\n  --target http://localhost:9000 --budget 60s"}</pre></div>
        </div>
      )}
    </section>
  );
}
