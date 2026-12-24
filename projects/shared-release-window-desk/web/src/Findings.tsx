import type { Evidence, Finding, Space } from "./types";
import { excerpt } from "./view";

export function Proof({ space, evidence }: { space: Space; evidence: Evidence[] }) {
  return (
    <div className="proofs">
      {evidence.map((e, i) => {
        const lines = excerpt(space, e);
        if (!lines.length) return null;
        const live = e.source.startsWith("live:");
        return (
          <figure key={i} className="proof">
            <figcaption><b>{live ? "Running now" : e.source}</b> {e.file}, line {e.line}</figcaption>
            <pre>{lines.map((l) => (
              <div key={l.number} className={l.hit ? "hit" : ""}><i>{l.number}</i>{l.text || " "}</div>
            ))}</pre>
          </figure>
        );
      })}
    </div>
  );
}

export function FindingCard({ space, finding, lead }: { space: Space; finding: Finding; lead?: string }) {
  return (
    <section className={`finding ${finding.level}`}>
      {lead && <p className="lead">{lead}</p>}
      <h3>{finding.title}</h3>
      <p>{finding.detail}</p>
      <Proof space={space} evidence={finding.evidence} />
      {finding.fix && <p className="fix"><b>What helps:</b> {finding.fix}</p>}
    </section>
  );
}
