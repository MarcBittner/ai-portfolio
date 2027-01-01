import type { Report } from "./core/rehearse.ts";
import type { Finding } from "./core/types.ts";

export function Findings({ report: r, busy, onFix }: { report: Report; busy: boolean; onFix: (f: Finding) => void }) {
  return (
    <section id="findings">
      <h2>What is wrong for {r.destination.name}</h2>
      {r.findings.length === 0 ? (
        <p>Nothing found. Images, signatures, Secrets, ConfigMaps, ARNs, regions, models and outbound hosts were compared with the destination file{r.unchecked.length ? ", except where that file has no list" : ""}.</p>
      ) : (
        <p className="lead">The buttons correct the rendered copy in this page. Make the same change in the values file of this environment.</p>
      )}
      <ul className="findings">
        {r.findings.map((f) => (
          <li key={`${f.object} ${f.line} ${f.title}`}>
            <p>
              <span className={`tag ${f.kind}`}>{f.kind === "stop" ? "Stops the sync" : "Arrives, but is wrong"}</span>
              <b>{f.title}</b>
            </p>
            <p>{f.why}</p>
            <p className="small">{r.steps[f.step].label}, {f.object}, line {f.line}{f.template ? `, from ${f.template}` : ""}. NIST 800-53: {f.controls.join(", ")}</p>
            <code className="sql">{f.found}</code>
            {f.fix ? <button type="button" disabled={busy} onClick={() => onFix(f)}>{f.fix.label}</button> : <p>{f.todo}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
