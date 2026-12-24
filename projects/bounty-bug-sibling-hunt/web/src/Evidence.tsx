import type { Case } from "./types";

export function Code({ source, findings }: Pick<Case, "source" | "findings">) {
  const flagged = new Set(findings.map((f) => f.line));
  return (
    <div className="code" tabIndex={0} aria-label="Source code">
      <pre>
        {source.trimEnd().split("\n").map((row, i) => (
          <span key={i} className={flagged.has(i + 1) ? "row hit" : "row"}>
            <i>{i + 1}</i>
            {row + "\n"}
          </span>
        ))}
      </pre>
    </div>
  );
}

export function Proof({ attack, findings }: Case) {
  return (
    <dl className="proof">
      <dt>Rule</dt>
      <dd>
        {findings.length === 0 && "No line flagged."}
        {findings.map((f) => (
          <div key={f.line}>
            Line {f.line}: <code>{f.arguments.join(", ")}</code> reaches <code>{f.read}</code> under the agent's own
            identity{f.via.length > 0 && <> through <code>{f.via.join(" > ")}</code></>}, with no check that counts.
          </div>
        ))}
      </dd>
      <dt>Attack</dt>
      <dd>
        An Otter user passes <code>{attack.argument} = {attack.value}</code>
        <div className={attack.leaks ? "out leak" : "out"}>{attack.evidence}</div>
      </dd>
      <dt>Owner</dt>
      <dd>{attack.owner_works ? "Normal use still works." : "Normal use is broken."}</dd>
    </dl>
  );
}
