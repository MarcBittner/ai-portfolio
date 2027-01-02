import { fullDay, monthDay } from "./days";
import type { Line } from "./types";

interface Props {
  line: Line;
  busy: boolean;
  approve: (day?: string) => void;
  open: () => void;
}

export function LineCard({ line, busy, approve, open }: Props) {
  return (
    <li className={`line${line.moved_from ? " moved" : ""}`} data-event={line.event}>
      <div className="when">
        {line.day ? <strong>{fullDay(line.day)}</strong> : (
          <strong>{line.days.length ? line.days.map(fullDay).join(" or ") : "No day yet"}</strong>
        )}
        {line.moved_from && <span className="tag">Moved. Was {fullDay(line.moved_from)}</span>}
      </div>
      <div className="what">{line.what}</div>
      {line.cost && <p className="cost">{line.cost}</p>}
      {line.reason && <p className="cost">For you to decide: {line.reason}</p>}
      {line.sentence?.words && (
        <button className="quote" onClick={open} title="Open the paper at this sentence">
          “{line.sentence.words}” <u>Show in the paper</u>
        </button>
      )}
      {line.how.length > 0 && (
        <details>
          <summary>How it was counted</summary>
          <dl>
            {line.how.map(([label, value]) => (
              <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
            ))}
          </dl>
          <a href={line.rule.url} target="_blank" rel="noreferrer">{line.rule.name}: {line.rule.url}</a>
        </details>
      )}
      {line.status !== "waiting" && (
        <div className="decide">
          {line.approved ? <span className="ok">✓ Approved: {monthDay(line.approved)}</span> : (
            <>
              {line.approval_lost && <span className="again">Your approval no longer holds.</span>}
              {line.day ? <button disabled={busy} onClick={() => approve()}>Approve</button>
                : line.days.map((d) => (
                  <button key={d} disabled={busy} onClick={() => approve(d)}>Approve {monthDay(d)}</button>
                ))}
            </>
          )}
        </div>
      )}
    </li>
  );
}
