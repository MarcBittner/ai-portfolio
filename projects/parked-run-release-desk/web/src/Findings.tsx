import type { Finding, Report } from "./types";
import { title } from "./view";

interface Props {
  report: Report;
  busy: boolean;
  onPick: (finding: string, option: string) => void;
  onWait: (window: string) => void;
  onAdvice: () => void;
  onUndo: () => void;
}

export function Findings({ report, busy, onPick, onWait, onAdvice, onUndo }: Props) {
  const open = report.findings.filter((f) => f.open).length;
  const roots = report.findings.filter((f) => !report.findings.some((g) => g.id === f.causedBy));
  const first = report.findings.find((f) => f.open)?.id;
  const one = (finding: Finding) => (
    <li key={finding.id}>
      <Item finding={finding} first={finding.id === first} busy={busy} onPick={onPick} onWait={onWait} />
      {report.findings.some((f) => f.causedBy === finding.id) && (
        <ul className="followups">{report.findings.filter((f) => f.causedBy === finding.id).map(one)}</ul>
      )}
    </li>
  );
  return (
    <section className="findings">
      <h2>What has to change first</h2>
      {report.findings.length === 0 && <p>Nothing. No open run and no new run is broken by this plan.</p>}
      {report.findings.length > 0 && (
        <p className="tools">
          <span>{open ? `${open} open` : "All settled"}</span>
          {open > 0 && <button className="main" disabled={busy} onClick={onAdvice}>Take the advice for all</button>}
          {report.fixes.length > 0 && <button disabled={busy} onClick={onUndo}>Undo all</button>}
        </p>
      )}
      <ul>{roots.map(one)}</ul>
      {report.unjudged.length > 0 && (
        <>
          <h3>Could not be judged</h3>
          <ul className="plain">{report.unjudged.slice(0, 12).map((text) => <li key={text}>{text}</li>)}</ul>
          {report.unjudged.length > 12 && <p>And {report.unjudged.length - 12} more.</p>}
        </>
      )}
    </section>
  );
}

function Item({ finding, first, busy, onPick, onWait }: Pick<Props, "busy" | "onPick" | "onWait"> & { finding: Finding; first: boolean }) {
  return (
    <details className={finding.open ? "open" : "settled"} open={first}>
      <summary>
        <span>{title(finding)}</span>
        {!finding.open && <em>{finding.options.find((o) => o.option === finding.chosen)?.label}</em>}
      </summary>
      <p className="reason">{finding.causedBy ? "Brought up by the choice above. " : ""}At {finding.state}: {finding.message}.</p>
      <div className="options">
        {finding.options.map((option) => (
          <button key={option.option} disabled={busy} aria-pressed={finding.chosen === option.option}
            className={option.works ? "" : "fails"}
            onClick={() => (option.window ? onWait(option.window) : onPick(finding.id, option.option))}>
            <strong>{option.label}</strong>
            {finding.advice === option.option && <span className="advised">Advised</span>}
            <span>
              {option.works ? option.cost : `Not enough. ${option.still}.`}
              {option.works && option.causes.length > 0 && ` Also needs ${option.causes.length === 1 ? "a role change" : "role changes"}.`}
            </span>
          </button>
        ))}
      </div>
    </details>
  );
}
