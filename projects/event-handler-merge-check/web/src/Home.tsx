import { useEffect, useState } from "react";
import { ranges, verdict } from "./logic";
import type { Desk, Input } from "./types";
import { Code, Copy } from "./ui";

export function Home({ desk, busy, check }: { desk: Desk; busy: boolean; check: (input: Input) => void }) {
  const { report, input, taken } = desk;
  const [draft, setDraft] = useState(input);
  useEffect(() => setDraft(input), [input]);
  const first = report.rows.find((r) => r.wrong > 0);
  const changed = draft.source !== input.source || draft.schema !== input.schema || draft.events !== input.events;
  return (
    <>
      <h1>Can this AI-written Kafka handler be merged?</h1>
      <p className="lead">For the engineer who reviews it. The bench reads the Java and runs it on an in-memory database through crashes, failed calls and two consumers at once.
        A trial ends wrong when the tables or messages differ from a run without trouble.</p>
      <div className="columns">
        <div>
          <section className={`card verdict ${report.merge ? "switch" : "keep"}`}>
            <h2><i aria-hidden="true">{report.merge ? "✓" : "✕"}</i> {verdict(report)}</h2>
            {report.merge ? <p>Now it needs your review of what the bench cannot see: business rules, load and events you did not give it.</p>
              : <p>It works while nothing goes wrong. {report.rows.filter((r) => r.wrong > 0).length} kinds of trouble leave wrong data behind.</p>}
            <div className="buttons">{first ? <><a className="button primary" href={`#/replay/${first.trial}`}>Replay a failure</a><a className="button" href="#/repair">Show the next repair</a></>
              : <><Copy text={input.source} label="Copy the handler" /><Copy text={input.schema} label="Copy the tables" /></>}</div>
          </section>
          <div className="scroll card flush"><table className="trials stack">
            <thead><tr><th>Trouble</th><th className="r">Wrong ends</th><th></th></tr></thead>
            <tbody>{report.rows.map((r) => (
              <tr key={r.id}>
                <td>{r.name}{r.example && <small>{r.example}</small>}</td>
                <td className="r">{r.tried === 0 ? <span className="muted">nothing to try</span> : <span className={r.wrong ? "bad" : "good"}>{r.wrong} of {r.tried}</span>}</td>
                <td>{r.trial && <a className="button" href={`#/replay/${r.trial}`} aria-label={`Replay: ${r.name}`}>Replay</a>}</td>
              </tr>))}</tbody>
          </table></div>
          {taken.length > 0 && <section className="card"><h2>Repairs taken</h2><ol>{taken.map((t, i) => <li key={i}>{t}</li>)}</ol></section>}
          {(report.notes.length > 0 || report.notRun.length > 0) && <section className="card"><h2>Good to know</h2><ul>
            {report.notRun.length > 0 && <li>Line {ranges(report.notRun)} never ran with these events. Add an event that gets there.</li>}
            {report.notes.map((n) => <li key={n}>{n}</li>)}</ul></section>}
        </div>
        <section className="card">
          <Code label="Handler: paste your own, with the event as a record" value={draft.source} onChange={(source) => setDraft({ ...draft, source })} />
          <Code label="Tables and first rows" value={draft.schema} onChange={(schema) => setDraft({ ...draft, schema })} />
          <Code label="Events, one JSON object on each line. The first field is the key." value={draft.events} onChange={(events) => setDraft({ ...draft, events })} />
          <div className="buttons"><button className="primary" disabled={busy || !changed} onClick={() => check(draft)}>Check this handler</button>
            <span className="muted">{changed ? "Changed, not checked yet." : "Change the text to check it again."}</span></div>
          <p className="muted small">The bench reads JdbcTemplate, KafkaTemplate, TransactionTemplate and @Transactional. It does not compile your code, and it does not read JPA.</p>
        </section>
      </div>
    </>
  );
}
