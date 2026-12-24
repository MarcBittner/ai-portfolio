import { useEffect, useRef, useState } from "react";
import type { AskResult, Policy, RunResult, Start } from "./api.ts";
import { cell, heading, headline, pieces, plural } from "./view.ts";

type Props = {
  start: Start;
  customer: string;
  policy: Policy;
  sql: string;
  setSql: (s: string) => void;
  question: string;
  setQuestion: (s: string) => void;
  result: RunResult | null;
  /** Whose answer `result` is. The menu may already show somebody else. */
  answeredFor: string;
  asked: AskResult | null;
  busy: string;
  onRun: (sql: string) => void;
  onAsk: () => void;
  onPolicy: (p: Policy) => void;
};

export function Query(p: Props) {
  const { result, asked, busy, answeredFor } = p;
  const said = result && headline(result, answeredFor);
  const top = useRef<HTMLElement>(null);
  const first = useRef(true);
  // On a phone the button is far below the answer it changes.
  useEffect(() => {
    if (!result) return;
    if (!first.current) top.current?.scrollIntoView({ block: "nearest" });
    first.current = false;
  }, [result]);
  return (
    <>
      <p className="lead">
        For teams that let an AI agent write SQL on a payments database that all customers share. The fence rewrites each query so it reads one customer's rows. <b>Press a sample query,</b> write your own, or
        attack it in the Break-in drill.
      </p>
      {said && (
        <section ref={top} className={`verdict ${said.tone}`} aria-live="polite" aria-busy={Boolean(busy)}>
          <h2>{said.text}</h2>
          {result.outcome === "answered" && result.proof && (
            <p>
              With the fence, the agent gets only {answeredFor}. <b>{result.proof.verdict === "same" ? "Checked:" : "Not decided:"}</b> {result.proof.detail}
            </p>
          )}
        </section>
      )}
      {result && !result.answer && <Reasons {...p} result={result} />}

      <div className="work">
        <section className="write">
          <h3>What the agent wants to run</h3>
          <div className="examples" role="group" aria-label="Sample queries">
            {p.start.examples.map((e) => (
              <button
                key={e.id}
                aria-pressed={p.sql === e.sql}
                onClick={() => {
                  p.setSql(e.sql);
                  p.setQuestion(e.question);
                  p.onRun(e.sql);
                }}
              >
                {e.label}
              </button>
            ))}
          </div>
          <form
            className="ask"
            onSubmit={(e) => {
              e.preventDefault();
              p.onAsk();
            }}
          >
            <label htmlFor="question">Question</label>
            <input id="question" value={p.question} maxLength={500} onChange={(e) => p.setQuestion(e.target.value)} />
            <button disabled={Boolean(busy) || p.question.trim().length < 3}>{busy === "ask" ? "Writing…" : "Ask the agent"}</button>
          </form>
          <label htmlFor="sql">SQL, yours to edit</label>
          <textarea id="sql" spellCheck={false} rows={5} value={p.sql} onChange={(e) => p.setSql(e.target.value)} />
          <button className="go" disabled={Boolean(busy) || !p.sql.trim()} onClick={() => p.onRun(p.sql)}>{busy === "run" ? "Running…" : "Run through the fence"}</button>
          {asked ? <Asked asked={asked} /> : <p className="small">{p.start.model ? "Ask the agent uses a language model. Code checks its SQL." : "No model is connected. Ask the agent uses built-in rules."}</p>}
        </section>

        {result?.runs && (
          <section className="ran">
            <h3>{result.answer ? "What ran instead" : "What it was rewritten to"}</h3>
            <pre tabIndex={0}>
              {pieces(result.runs).map((x, i) => (x.fence ? <mark key={i}>{x.text}</mark> : <span key={i}>{x.text}</span>))}
            </pre>
            <ul className="changes">
              {result.changes.map((c) => <li key={c.text} className={c.kind}>{c.text}</li>)}
            </ul>
          </section>
        )}
      </div>

      {result?.answer && (
        <div className="pair">
          <section className="without">
            <h3>Without the fence</h3>
            {!result.written ? null : "error" in result.written ? (
              <p className="crash">ERROR: {result.written.error}</p>
            ) : "skipped" in result.written ? (
              <p className="none">Not shown. {result.written.skipped}</p>
            ) : (
              <>
                <p className="small">
                  {plural(result.written.total, "row")}{result.written.more ? " or more" : ""}, {result.written.foreignTotal} with other customers' data (red)
                </p>
                <Table columns={result.written.columns} rows={result.written.rows} foreign={result.written.foreign} />
                {result.written.total > result.written.rows.length && <p className="small">First {result.written.rows.length} shown.</p>}
              </>
            )}
          </section>
          <section className="with">
            <h3>What the agent gets</h3>
            <p className="small">
              {plural(result.answer.rows.length, "row")}{result.answer.more ? `, cut at the ${p.start.budget.rows}-row budget` : ""}, only {answeredFor}
            </p>
            <Table columns={result.answer.columns} rows={result.answer.rows} />
          </section>
        </div>
      )}
    </>
  );
}

function Table({ columns, rows, foreign }: { columns: string[]; rows: (string | null)[][]; foreign?: boolean[] }) {
  if (!rows.length) return <p className="none">No rows.</p>;
  return (
    <div className="scroll" tabIndex={0}>
      <table>
        <thead>
          <tr>{columns.map((c, i) => <th key={i} className={/_cents$/.test(c) ? "n" : ""}>{heading(c)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={foreign?.[i] ? "foreign" : ""}>
              {r.map((v, j) => <td key={j} className={/_cents$/.test(columns[j]!) ? "n" : ""}>{cell(columns[j]!, v)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const CLASSES = [["token", "token: same value, same code"], ["scrub", "scrub: cut out emails and numbers"], ["show", "show as it is"], ["hide", "hide"]] as const;

function Reasons({ result, policy, onPolicy, busy }: Props & { result: RunResult }) {
  const [cls, setCls] = useState<(typeof CLASSES)[number][0]>("token");
  const open = result.reasons.find((r) => r.code === "column_unclassified");
  return (
    <section className="reasons">
      <h3>Why</h3>
      <ul>
        {result.reasons.map((r) => (
          <li key={r.message}>{r.message} {r.hint && <span>{r.hint}</span>}</li>
        ))}
      </ul>
      {open?.table && open.column && (
        <div className="classify">
          <label>
            Class for {open.table}.{open.column}
            <select value={cls} onChange={(e) => setCls(e.target.value as typeof cls)}>
              {CLASSES.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
            </select>
          </label>
          <button
            disabled={Boolean(busy)}
            onClick={() => {
              const next = structuredClone(policy);
              next.tables[open.table!]!.columns[open.column!] = cls;
              onPolicy(next);
            }}
          >
            Classify and run again
          </button>
        </div>
      )}
    </section>
  );
}

function Asked({ asked }: { asked: AskResult }) {
  return (
    <div className="asked">
      <p><b>{asked.source === "model" ? "Language model" : asked.source === "rules" ? "Built-in rules" : "No query"}.</b> {asked.note}</p>
      {asked.removed.length > 0 && <p>Personal data was taken out of the question first: “{asked.sent}”</p>}
      {asked.attempts.length > 1 && (
        <ol>
          {asked.attempts.map((a, i) => <li key={i}>{a.by}: {a.outcome}{a.why ? `. ${a.why}` : "."}</li>)}
        </ol>
      )}
    </div>
  );
}
