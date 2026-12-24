import { useState } from "react";
import { answered, costReason, count, percent, usd, usd0 } from "./logic";
import type { Answers, Basis, CartonQuestion, Check, Column, CostQuestion, MissingQuestion, Question, Work } from "./types";

interface Props {
  check: Check;
  work: Work;
  busy: boolean;
  reading: boolean;
  onAnswer: (a: Answers) => void;
  onEmail: (text: string) => void;
}

const TITLES: Record<Question["id"], string> = {
  cost: "Which column is our cost now?",
  carton: "Is the cost for one, or for the whole carton?",
  missing: "The email ends some collections. Stop selling them?",
};

export function Questions({ check, work, busy, reading, onAnswer, onEmail }: Props) {
  const [changing, setChanging] = useState<Question["id"] | null>(null);
  const next = changing ?? check.questions.find((q) => q.open)?.id;
  const give = (a: Answers) => {
    setChanging(null);
    onAnswer({ ...work.answers, ...a });
  };
  return (
    <section aria-label="Questions about this file">
      <ol className="questions">
        {check.questions.map((q, i) => (
          <li key={q.id} className={`card question ${q.open ? "open" : "answered"} ${q.id === next ? "current" : ""}`}>
            <div className="qhead">
              <span className="num" aria-hidden="true">{q.open ? i + 1 : "✓"}</span>
              <div className="grow">
                <h3>{q.id === next || q.open ? TITLES[q.id] : answered(q)}</h3>
                {q.id !== next && (
                  <p className="quiet">
                    {q.open ? "Comes next" : q.by === "last file" ? "Saved from the last file, tested on this one: it still fits" : "Your answer"}
                  </p>
                )}
              </div>
              {q.id !== next && !q.open && (
                <button className="link" disabled={busy} onClick={() => setChanging(q.id)}>Change</button>
              )}
            </div>
            {q.id === next && q.id === "cost" && <Cost q={q} busy={busy} onPick={(cost) => give({ cost })} />}
            {q.id === next && q.id === "carton" && (
              <Carton q={q} column={check.carton_column} quote={(work.reading ?? check.email).carton_quote} busy={busy} onPick={(carton) => give({ carton })} />
            )}
            {q.id === next && q.id === "missing" && (
              <Missing q={q} check={check} work={work} busy={busy} reading={reading} onPick={(missing) => give({ missing })} onEmail={onEmail} />
            )}
          </li>
        ))}
      </ol>
      {!check.questions.some((q) => q.id === "missing") && check.summary.missing > 0 && (
        <details className="card">
          <summary>{count(check.summary.missing, "SKU is", "SKUs are")} not in this file. Does the vendor's email say why?</summary>
          <p>Until an email says that a collection ends, missing SKUs keep selling at today's price.</p>
          <Email check={check} work={work} reading={reading} onEmail={onEmail} />
        </details>
      )}
    </section>
  );
}

function Cost({ q, busy, onPick }: { q: CostQuestion; busy: boolean; onPick: (name: string) => void }) {
  const gone = q.saved && !q.columns.some((c) => c.name === q.saved);
  const near = q.columns.filter((c) => c.sales30_gap !== null);
  const shown = near.length ? near : q.columns;
  // Columns that cannot be our cost make way on a phone, so the ones to compare fit side by side.
  const far = (c: Column) => (shown.includes(c) ? "" : "far");
  return (
    <div className="qbody">
      <p>
        {!q.saved ? "This vendor has no saved cost column yet." : gone ? (
          <>Last month our cost was in the column <b>{q.saved}</b>. That column is gone.</>
        ) : (
          <>Last month our cost was in the column <b>{q.saved}</b>.</>
        )}{" "}
        {costReason(q)}
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Our SKU</th><th className="n">Cost last month</th>
              {q.columns.map((c) => <th key={c.name} className={`n ${far(c)}`}>{c.name}</th>)}
            </tr>
          </thead>
          <tbody>
            {q.examples.map((e) => (
              <tr key={e.sku}>
                <td className="sku">{e.sku}</td><td className="n">{usd(e.last ?? null)}</td>
                {q.columns.map((c) => {
                  const same = Number(e[c.name]?.replace(/[$,]/g, "")) === Number(e.last);
                  return <td key={c.name} className={`n ${far(c)} ${same ? "match" : ""}`}>{e[c.name] || "blank"}{same && <span className="sr"> same as last month</span>}</td>;
                })}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={2}>Same to the cent, of {shown[0]?.rows} rows{q.singles ? " not in cartons" : ""}</td>
              {q.columns.map((c) => <td key={c.name} className={`n ${far(c)} ${c.same ? "match" : ""}`}>{c.same}</td>)}
            </tr>
            <tr>
              <td colSpan={2}>Usual change from last month</td>
              {q.columns.map((c) => <td key={c.name} className={`n ${far(c)}`}>{percent(c.median)}</td>)}
            </tr>
          </tfoot>
        </table>
      </div>
      <div className="choices">
        {shown.map((c) => (
          <div key={c.name} className="choice">
            <button className={c.name === q.recommended ? "primary" : ""} disabled={busy} onClick={() => onPick(c.name)}>
              Use {c.name}
            </button>
            <p>
              {c.up || c.down ? `${count(c.up, "price")} up, ${c.down} down.` : "No price changes."}{" "}
              {Number(c.sales30_gap) !== 0 && c.sales30_gap !== null && (
                <b className={Number(c.sales30_gap) < 0 ? "bad" : ""}>
                  {usd0(Math.abs(Number(c.sales30_gap)))} {Number(c.sales30_gap) < 0 ? "less" : "more"} in 30 days of sales than with {q.answer}.
                </b>
              )}
              {c.name === q.recommended && <span className="tag good">Fits best</span>}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

function Carton({ q, column, quote, busy, onPick }: {
  q: CartonQuestion; column: string; quote: string; busy: boolean; onPick: (a: Record<string, Basis>) => void;
}) {
  const [pick, setPick] = useState<Record<string, Basis>>(q.answer);
  return (
    <div className="qbody">
      <p>
        Some rows have more than 1 in <b>{column}</b>. If the cost is for the whole carton, it must be divided first. If it is for one, dividing would sell the item far too cheap.
      </p>
      {quote && <blockquote>{quote} <cite>The vendor's email</cite></blockquote>}
      <div className="scroll">
        <table className="cartons">
          <thead><tr><th>Carton of</th><th className="n">Rows</th><th>What the costs show</th><th>Read the cost as</th></tr></thead>
          <tbody>
            {q.cartons.map((g) => (
              <tr key={g.size}>
                <td className="sku" data-label="Carton of">{g.size}</td>
                <td className="n" data-label="Rows">{g.rows}</td>
                <td className="wide">
                  {g.recommended === "carton"
                    ? `${g.per_carton} of ${g.rows} rows cost about ${g.size} times as much as last month.`
                    : `${g.each} of ${g.rows} rows moved like the rest of the file.`}
                  <small>{g.example}</small>
                </td>
                <td>
                  <select aria-label={`Cost of cartons of ${g.size}`} value={pick[g.size] ?? g.recommended}
                    onChange={(e) => setPick({ ...pick, [g.size]: e.target.value as Basis })}>
                    <option value="carton">for the carton</option>
                    <option value="each">for one</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button className="primary" disabled={busy} onClick={() => onPick(pick)}>Confirm carton reading</button>
    </div>
  );
}

function Missing({ q, check, work, busy, reading, onPick, onEmail }: {
  q: MissingQuestion; check: Check; work: Work; busy: boolean; reading: boolean;
  onPick: (a: "stop" | "keep") => void; onEmail: (text: string) => void;
}) {
  return (
    <div className="qbody">
      <p>
        <b>{count(q.named, "SKU")}</b> from {q.collections.join(" and ")} {q.named === 1 ? "is" : "are"} missing from the file, and the email says {q.collections.length === 1 ? "this collection is" : "these collections are"} discontinued.{" "}
        {q.unexplained > 0 && <>Another {q.unexplained} are missing with no reason given. They keep selling at today's price.</>}
      </p>
      {q.still_listed.length > 0 && (
        <p className="warn">The email and the file disagree: {q.still_listed.join(" and ")} still {q.still_listed.length === 1 ? "has a price" : "have prices"} in the file, so {q.still_listed.length === 1 ? "it stays" : "they stay"} on sale.</p>
      )}
      <Email check={check} work={work} reading={reading} onEmail={onEmail} />
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => onPick("stop")}>Stop selling {q.named}</button>
        <button disabled={busy} onClick={() => onPick("keep")}>Keep all {q.named}</button>
      </div>
    </div>
  );
}

function Email({ check, work, reading, onEmail }: { check: Check; work: Work; reading: boolean; onEmail: (text: string) => void }) {
  const [text, setText] = useState(work.email);
  const r = work.reading ?? check.email;
  return (
    <div className="email">
      <label>
        The vendor's email
        <textarea rows={7} maxLength={6000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the email that came with the file." />
      </label>
      <button disabled={reading || !text.trim()} onClick={() => onEmail(text)}>{reading ? "Reading..." : "Read this email"}</button>
      <div className="found" aria-live="polite">
        <p><span className={`tag ${r.source === "model" ? "good" : ""}`}>{r.source === "model" ? "Read by a language model" : "Read by fixed rules"}</span> {r.note}</p>
        {text !== work.email && <p className="quiet">You changed the text. Press Read this email to use it.</p>}
        <ul>
          {r.claims.map((c) => <li key={c.collection}><b>{c.collection}</b> ends: “{c.quote}”</li>)}
          {!r.claims.length && work.email.trim() && <li>No collection of this vendor ends in this email.</li>}
          {r.thrown.map((t) => <li key={t} className="bad">Thrown out. {t}</li>)}
        </ul>
      </div>
    </div>
  );
}
