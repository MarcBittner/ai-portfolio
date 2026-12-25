import type { Case } from "./types";

export function Code({ source, findings, changed }: Pick<Case, "source" | "findings" | "changed">) {
  const flagged = new Set(findings.map((f) => f.line));
  return (
    <div className="code" tabIndex={0} aria-label="Source code">
      <pre>
        {source.trimEnd().split("\n").map((row, i) => (
          <span key={i} className={flagged.has(i + 1) ? "row hit" : changed.includes(i + 1) ? "row new" : "row"}>
            <i>{i + 1}</i>
            {row + "\n"}
          </span>
        ))}
      </pre>
    </div>
  );
}

export function Proof({ attack, findings, changed }: Case) {
  return (
    <dl className="proof">
      <dt>Rule</dt>
      <dd>
        {findings.length === 0 && (changed.length ? `No line flagged. Line ${changed.join(", ")} now reads as the user.` : "No line flagged.")}
        {findings.map((f) => (
          <div key={f.line}>
            Line {f.line}: <code>{f.arguments.join(", ")}</code> reaches <code>{f.read}</code> under the agent's own
            identity{f.via.length > 0 && <> through <code>{f.via.join(" > ")}</code></>}, with no check that counts.
          </div>
        ))}
      </dd>
      <dt>Attack</dt>
      <dd>
        {attack.foreign ? "A user at the company Otter passes an id that belongs to Heron: " : "A user at the company Otter passes "}
        <code>{attack.argument} = {attack.value}</code>
        <div className={attack.leaks ? "out leak" : "out"}>{attack.evidence}</div>
      </dd>
      <dt>Owner</dt>
      <dd>{attack.owner_works ? "The owner of the data can use the tool." : "The owner of the data is refused too."}</dd>
    </dl>
  );
}
