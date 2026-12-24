import type { Criterion, Result } from "./types";
import { mark, type Verdicts } from "./view";

export function Marked({ text, result }: { text: string; result?: Result }) {
  return (
    <div className="paper" tabIndex={0} aria-label="Text of the piece">
      {mark(text, result?.findings.map((f) => f.quote) ?? []).map((p, i) =>
        p.hit < 0 ? <span key={i}>{p.text}</span> : <mark key={i}>{p.text}<sup>{p.hit + 1}</sup></mark>)}
    </div>
  );
}

export function Findings({ result, standard, critical, verdicts, onVerdict }: {
  result: Result; standard: Record<string, Criterion>; critical: string[];
  verdicts?: Verdicts; onVerdict?: (i: number, keep: boolean) => void;
}) {
  const name = (k: string) => standard[k]?.name ?? (k || "No name");
  return (
    <div className="findings">
      <p className={`source ${result.source}`}>
        <b>{result.source === "model" ? "Read by the rules and a model" : "Read by the rules"}</b> {result.label}
      </p>
      {result.findings.length === 0 && <p><b>No flaw found.</b> The points below marked “not checked” still need your eye.</p>}
      <ol>
        {result.findings.map((f, i) => (
          <li key={i} className={verdicts?.[i] === false ? "dropped" : ""}>
            <div className="row">
              <b>{name(f.criterion)}</b>
              <span className={`tag ${critical.includes(f.criterion) ? "hold" : "unproven"}`}>
                {critical.includes(f.criterion) ? "critical" : "important"}
              </span>
              <small>{f.by === "model" ? "model, quote checked" : "rule"}</small>
            </div>
            <q>{f.quote}</q>
            <p>{f.why}</p>
            {onVerdict && (
              <div className="row" role="group" aria-label={`Finding ${i + 1}`}>
                <button className="quiet" aria-pressed={verdicts?.[i] === true} onClick={() => onVerdict(i, true)}>Keep</button>
                <button className="quiet" aria-pressed={verdicts?.[i] === false} onClick={() => onVerdict(i, false)}>Drop</button>
              </div>
            )}
          </li>
        ))}
      </ol>
      {result.not_checked.length > 0 && (
        <details open>
          <summary>{result.not_checked.length} not checked by the rules</summary>
          <ul>{result.not_checked.map((n) => <li key={n.criterion}><b>{name(n.criterion)}.</b> {n.why}</li>)}</ul>
        </details>
      )}
      {result.discarded.length > 0 && (
        <details>
          <summary>{result.discarded.length} model finding(s) thrown away</summary>
          <ul>{result.discarded.map((d, i) => <li key={i}><b>{name(d.criterion)}.</b> {d.reason}</li>)}</ul>
        </details>
      )}
    </div>
  );
}
