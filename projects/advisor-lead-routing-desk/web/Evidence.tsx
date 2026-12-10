import type { Arm, Eval } from "./api";

export function Evidence({ evalResult, arms }: { evalResult?: Eval; arms: Arm[] }) {
  return (
    <div className="grid">
      <section className="panel" id="eval">
        <h2>
          Eval score {evalResult && <span className={`tag ${evalResult.passed ? "delivered" : "dead-letter"}`}>{evalResult.passed ? "gate passed" : "gate failed"}</span>}
        </h2>
        {evalResult && (
          <>
            <p className="hint">{evalResult.cases} labelled inquiries, scored on the rules path. A change that drops below a gate fails the build.</p>
            <table>
              <thead><tr><th>Measure</th><th>Score</th><th>Gate</th></tr></thead>
              <tbody>
                {evalResult.metrics.map((m) => <tr key={m.name}><td>{m.name}</td><td>{m.score}%</td><td>≥ {m.gate}%</td></tr>)}
              </tbody>
            </table>
            {evalResult.misses.length > 0 && (
              <details>
                <summary>Cases it gets wrong: {evalResult.misses.length}</summary>
                <ul>{evalResult.misses.map((m) => <li key={m.text}>“{m.text}” expected {m.expected}; got {m.got}</li>)}</ul>
              </details>
            )}
          </>
        )}
      </section>
      <section className="panel">
        <h2>Experiment: routing flag</h2>
        <p className="hint">The same simulated week of {arms[0]?.leads} leads through both sides of the flag.</p>
        <table>
          <thead><tr><th>Strategy</th><th>Assigned</th><th>To a specialist</th><th>Busiest advisor</th></tr></thead>
          <tbody>
            {arms.map((a) => (
              <tr key={a.strategy}><td>{a.strategy}</td><td>{a.assignedPct}%</td><td>{a.specialistPct}%</td><td>{a.busiestAdvisorPct}% full</td></tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
