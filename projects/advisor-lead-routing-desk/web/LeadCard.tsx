import type { Decision, LeadEvent, Summary } from "./api";

export function LeadCard({ events }: { events: LeadEvent[] }) {
  const summary = events.find((e) => e.type === "lead.summarized")?.data as Summary | undefined;
  const decision = events.find((e) => e.type === "lead.routed" || e.type === "lead.escalated")?.data as Decision | undefined;
  if (!summary) return null;
  return (
    <section className="panel" id="card">
      <h2>3. What the advisor sees</h2>
      <p>
        <span className={`tag ${summary.urgency === "this week" ? "urgent" : ""}`}>{summary.urgency}</span>{" "}
        <span className="tag">{summary.careType}</span> <small>written by {summary.label}</small>
      </p>
      <p className="summary">{summary.summary}</p>
      {summary.rejected && (
        <p className="bad">
          Rejected model answer: {summary.rejected.careType}, {summary.rejected.urgency}. “{summary.rejected.summary}”
        </p>
      )}
      {summary.checks.length > 0 && (
        <ul className="checks">
          {summary.checks.map((c) => (
            <li key={c.name} className={c.ok ? "" : "bad"}>{c.ok ? "✓" : "✗"} {c.name}: {c.detail}</li>
          ))}
        </ul>
      )}
      {decision && (
        <>
          <h3>{decision.advisor ? `Routed to ${decision.advisor.name}` : "Sent to the team lead"} <small>({decision.strategy})</small></h3>
          <table>
            <thead><tr><th>Advisor</th><th>Score</th><th>Reason</th></tr></thead>
            <tbody>
              {decision.candidates.map((c) => (
                <tr key={c.id} className={c.score === null ? "out" : ""}>
                  <td>{c.name}</td><td>{c.score ?? "excluded"}</td><td>{c.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
