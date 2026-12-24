import { useEffect, useState } from "react";
import type { Report, Rule } from "./types";

type Props = { rules: Rule[]; report: Report; rule: string; locked: boolean; busy: boolean; onRule: (sql: string) => void };

export function RuleAndRuns({ rules, report, rule, locked, busy, onRule }: Props) {
  const [draft, setDraft] = useState(rule);
  useEffect(() => setDraft(rule), [rule]);
  const preset = rules.find((r) => r.sql === rule);
  return (
    <section id="rule">
      <h2>1. The load rule and its six runs</h2>
      <p>The load rule is the SQL that runs once per file. Pick one, or write your own. Every change runs all six again.</p>
      <div className="two">
        <fieldset disabled={locked}>
          <legend>Load rule</legend>
          {rules.map((r) => (
            <label key={r.id} className={`pick ${preset?.id === r.id ? "on" : ""}`}>
              <input type="radio" name="rule" checked={preset?.id === r.id} onChange={() => onRule(r.sql)} />
              <span><b>{r.name}</b><small>{r.about}</small></span>
            </label>))}
          {!preset && <p className="pick on"><span><b>Your own SQL</b><small>Edited below.</small></span></p>}
          <details>
            <summary>Show and edit the SQL</summary>
            <p><small>Tables: <code>events</code> is what is stored, <code>incoming</code> is the file. DuckDB SQL: INSERT, UPDATE, DELETE and MERGE.</small></p>
            <textarea aria-label="Load rule SQL" spellCheck={false} rows={16} maxLength={10000} value={draft} onChange={(e) => setDraft(e.target.value)} />
            <button className="primary" disabled={busy} onClick={() => onRule(draft)}>Rehearse this SQL</button>
          </details>
        </fieldset>
        <div>
          {report.rule_error ? <p className="error" role="alert">{report.rule_error}</p> : (
            <ul className="runs">
              {report.runs.map((r) => (
                <li key={r.id} className={r.wrong ? "fail" : "pass"}>
                  <details>
                    <summary>
                      <span><b>{r.name}</b><small>{r.about}</small></span>
                      <em>{r.wrong ? `${r.wrong} wrong` : "Correct"}</em>
                    </summary>
                    {r.wrong ? (
                      <div className="scroll">
                        <table className="wrongs">
                          <thead><tr><th>Record</th><th>Problem</th><th>Stored</th><th>Should be</th></tr></thead>
                          <tbody>{r.records.map((w) => (
                            <tr key={w.feed + w.record_id}><td>{w.record_id}</td><td>{w.problem}</td><td data-label="Stored: ">{w.have}</td><td data-label="Should be: ">{w.should}</td></tr>))}</tbody>
                        </table>
                        {r.answers_wrong.length > 0 && <p><small>Batches answered wrongly: {r.answers_wrong.join(", ")}</small></p>}
                      </div>) : <p><small>Every stored record matches the highest version its source sent.</small></p>}
                  </details>
                </li>))}
            </ul>)}
        </div>
      </div>
    </section>
  );
}
