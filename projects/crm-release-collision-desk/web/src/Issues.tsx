import { useState } from "react";
import { Diff } from "./App";
import type { Issue, Report } from "./types";
import { many, money } from "./view";

export function Issues({ report, apply, include }: { report: Report; apply: (id: string) => void; include: (id: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const shown = report.issues.some((i) => i.id === open) ? open : report.issues[0].id;
  return (
    <div className="issues">
      {report.issues.map((i) => <One key={i.id} {...{ i, report, apply, include }} open={i.id === shown} toggle={() => setOpen(i.id === shown ? "none" : i.id)} />)}
    </div>
  );
}

function One({ i, report, apply, include, open, toggle }: { i: Issue; report: Report; open: boolean; toggle: () => void; apply: (id: string) => void; include: (id: string) => void }) {
  const [record, setRecord] = useState(i.records[0] ?? "");
  const id = i.records.includes(record) ? record : i.records[0], trace = id ? report.traces[id] : null;
  return (
    <article className={`issue ${i.loud ? "loud" : "silent"}`}>
      <button className="head" aria-expanded={open} onClick={toggle}>
        <span className="tag">{i.loud ? "Fails with an error" : "No error shown"}</span>
        <strong>{i.title}</strong>
        <small>{i.changes.join(" + ")}{i.records.length > 0 && `. ${many(i.records.length, "renewal")}${report.money && `, ${money(i.premium)} ${report.money}`}`}</small>
      </button>
      {open && (
        <div className="inside">
          <p>{i.detail}</p>
          <p className="where"><code>{i.file}</code>{i.line > 0 && <>, line {i.line}</>}</p>
          {i.line_text && <pre>{i.line_text}</pre>}
          {trace && (
            <div className="trace">
              <label>What happens to <select value={id} onChange={(e) => setRecord(e.target.value)}>{i.records.map((r) => <option key={r} value={r}>{report.traces[r].name}{report.money && `, ${money(report.traces[r].premium)}`}</option>)}</select></label>
              <div className="sides">
                <div><h4>Today</h4><ol>{trace.before.map((s, n) => <li key={n}>{s}</li>)}</ol></div>
                <div><h4>After this release</h4><ol>{trace.after.map((s, n) => <li key={n}>{s}</li>)}</ol></div>
              </div>
            </div>
          )}
          {i.fix ? (
            <div className="fix"><button className="primary" onClick={() => apply(i.fix!.id)}>{i.fix.title}</button> <small>{many(i.fix.hours, "hour")} for {i.fix.owner}</small><Diff lines={i.fix.diff} /></div>
          ) : i.goes_away_with.length ? (
            <div className="fix">{i.goes_away_with.map((c) => <button key={c} className="primary" onClick={() => include(c)}>Release it together with {c}</button>)}</div>
          ) : (
            <p className="nofix">There is no automatic fix. Take {i.changes.join(" or ")} out, or change a file below.</p>
          )}
        </div>
      )}
    </article>
  );
}
