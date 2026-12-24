import type { Finding } from "./types";
import { status } from "./view";

const CHECKS: Record<string, string> = {
  auth: "an authenticated scan", remote: "a network scan", manual: "a human retest",
};

function Detail({ f }: { f: Finding }) {
  return (
    <div className="detail">
      <p>{f.why}</p>
      <p><strong>Do next: {f.action}</strong></p>
      <p className="muted">
        {f.vuln} · proven by {CHECKS[f.check]} · first seen {f.first_seen} · due {f.due}
        {f.ticket_severity !== f.severity && ` · ticket says ${f.ticket_severity}, scanner said ${f.severity}`}
        {f.tickets.length > 1 && ` · same flaw as ${f.tickets.join(", ")}`}
      </p>
      <ol className="timeline">
        {f.timeline.map((e, i) => (
          <li key={i} className={e.tone}><time>{e.date}</time><span>{e.what}</span></li>
        ))}
      </ol>
    </div>
  );
}

export function Findings({ findings, open, onOpen }: {
  findings: Finding[]; open: string | null; onOpen: (key: string | null) => void;
}) {
  if (!findings.length) return <p className="muted">Nothing here.</p>;
  return (
    <ul className="findings">
      {findings.map((f) => {
        const s = status(f);
        const shown = open === f.key;
        return (
          <li key={f.key} id={`f-${f.ticket}`} className={shown ? "shown" : ""}>
            <button className="row" aria-expanded={shown} onClick={() => onOpen(shown ? null : f.key)}>
              <span className={`badge ${s.tone}`}>{s.label}</span>
              <span className="what">
                <strong>{f.title}</strong>
                <span className="muted">
                  {f.ticket} · {f.asset} · {f.severity}{f.kev && " · KEV"}{f.pci && " · PCI scope"}
                </span>
              </span>
              <span className="team">{f.team}<span className="muted">Tracker: {f.claim}</span></span>
              <span className="days">{f.days_over > 0 ? `${f.days_over} d past due` : ""}</span>
            </button>
            {shown && <Detail f={f} />}
          </li>
        );
      })}
    </ul>
  );
}
