import { useState } from "react";
import { marks, type Draft, type Evidence, type Finding, type Patch, type Report } from "./model";

export function Sql({ text, from }: { text: string; from?: string }) {
  return <pre className="sql">{from === undefined ? text : marks(from, text).map((m, i) => (m.fresh ? <mark key={i}>{m.text}</mark> : m.text))}</pre>;
}

export function Rows({ columns, rows, more }: { columns: string[]; rows: string[][]; more: number }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr>{columns.map((c, i) => <th key={i}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v}</td>)}</tr>)}
          {!rows.length && <tr><td colSpan={columns.length || 1}>No rows</td></tr>}
        </tbody>
      </table>
      {more > 0 && <p className="more">and {more} more</p>}
    </div>
  );
}

const say = (v: string[]) => (v.length ? (v.length > 4 ? `${v.slice(0, 4).join(", ")} and ${v.length - 4} more` : v.join(", ")) : "nothing");

function Proof({ e }: { e: Evidence }) {
  return (
    <details open>
      <summary>See it in the log “{e.log}”</summary>
      <div className="proof">
        <div><h4>The log</h4><Rows {...e} /></div>
        <div>
          <h4>The query returns</h4>
          {e.got.error ? <p>{e.got.error}</p> : <Rows {...e.got} />}
          <h4>It should return</h4><p className="mono">{say(e.expected)}</p>
        </div>
      </div>
    </details>
  );
}

function Open({ f, n, busy, fix }: { f: Finding; n: number; busy: boolean; fix: (label: string, p: Patch) => void }) {
  return (
    <li className="open">
      <h3><b>{n}</b>{f.title}</h3>
      <p>{f.text}</p>
      {f.after && <><h4>The repair: of all small changes tried, this one is right on the most logs</h4><Sql from={f.before} text={f.after} /></>}
      {f.note && <p>{f.note}</p>}
      <div className="buttons">
        {f.fixes.map((x, i) => (
          <button key={x.label} className={i ? "" : "main"} disabled={busy} onClick={() => fix(x.label, x.patch)}>{x.label}</button>
        ))}
        {!f.fixes.length && <p>There is no ready fix. Edit the draft and run the checks again.</p>}
      </div>
      {f.evidence && <Proof e={f.evidence} />}
    </li>
  );
}

export function Findings({ report: r, draft, busy, said, fix, undo }: {
  report: Report; draft: Draft; busy: boolean; said: string; fix: (label: string, p: Patch) => void; undo: () => void;
}) {
  const [picked, setPicked] = useState(0);
  const at = Math.min(picked, Math.max(0, r.findings.length - 1));
  const c = r.counts;
  return (
    <>
      <div className={r.ready ? "verdict ready" : "verdict"}>
        <p className="kicker">{r.ready ? "This exercise can go to learners" : "Do not publish this exercise yet"}</p>
        <h2>{r.verdict}</h2>
        <p>{r.summary}.{r.findings.length > 0 && ` ${r.findings.length} to fix${r.findings.length > 1 ? ", start with number 1" : ""}.`}</p>
        {r.answers.length > 0 && (
          <table className="matrix">
            <thead><tr><td /><th>Checker says right</th><th>Checker says wrong</th></tr></thead>
            <tbody>
              <tr><th>Answer is right</th><td>{c["right passes"]}</td>
                <td className={c["right fails"] ? "alarm" : ""}>{c["right fails"] + c.fair}{c.fair > 0 && <small> {c.fair} fairly, the task asks for it</small>}</td></tr>
              <tr><th>Answer is wrong</th><td className={c["wrong passes"] ? "alarm" : ""}>{c["wrong passes"]}</td><td>{c["wrong fails"]}</td></tr>
            </tbody>
          </table>
        )}
        {(c.guess > 0 || c["no log tells"] > 0) && (
          <p className="small">Not counted: {[c.guess > 0 && `${c.guess} on a number the task never says`,
            c["no log tells"] > 0 && `${c["no log tells"]} that no log here can tell from the model answer`].filter(Boolean).join(", ")}.</p>
        )}
      </div>
      <p className="said" role="status">{said}</p>
      {r.findings.length > 0 && (
        <ol className="findings">
          {r.findings.map((f, i) => i === at
            ? <Open key={f.kind + f.title} f={f} n={i + 1} busy={busy} fix={(l, p) => { setPicked(0); fix(l, p); }} />
            : <li key={f.kind + f.title}><button className="line" onClick={() => setPicked(i)}><b>{i + 1}</b>{f.title}</button></li>)}
        </ol>
      )}
      {r.waiting && <p className="small">The checker itself is judged once the model answer is right.</p>}
      {draft.changes.length > 0 && (
        <div className="done">
          <h4>Changed so far</h4>
          <ul>{draft.changes.map((x, i) => <li key={i}>{x}</li>)}</ul>
          <button disabled={!draft.past.length} onClick={undo}>Undo the last change</button>
        </div>
      )}
    </>
  );
}
