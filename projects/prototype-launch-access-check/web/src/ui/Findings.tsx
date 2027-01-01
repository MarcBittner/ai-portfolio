import type { Report } from "../engine/types";
import { readable } from "./order";

interface Props { report: Report; open: string; onOpen: (id: string) => void; answered: string[]; onAnswer: (id: string, yes: boolean) => void }

export function Findings({ report, open, onOpen, answered, onAnswer }: Props) {
  const untried = report.cells.filter((c) => c.status === "unproven");
  return <>
    {!report.findings.length && <p className="calm">No leak, and nobody is locked out.</p>}
    <ul className="findings">
      {report.findings.map((f) => (
        <li key={f.id} className={f.kind}>
          <button className="head" aria-expanded={open === f.id} onClick={() => onOpen(open === f.id ? "" : f.id)}>
            <span className={`tag ${f.kind}`}>{f.kind === "leak" ? "Leak" : "Locked out"}</span>
            <span>{f.title}</span>
            {f.personal && <span className="tag person">personal data</span>}
          </button>
          {open === f.id && (
            <div className="proof">
              <p><b>Why:</b> {f.why}</p>
              <p><b>Who tried:</b> {f.evidence.who}</p>
              <p><b>What ran here:</b></p>
              <pre tabIndex={0}>{f.evidence.sql}</pre>
              <p><b>The answer:</b> {f.evidence.said}</p>
              {f.evidence.rows.length > 0 && (
                <div className="wide">
                  <table>
                    <thead><tr>{readable(f.evidence.rows).map((k) => <th key={k}>{k}</th>)}</tr></thead>
                    <tbody>{f.evidence.rows.map((r, i) => <tr key={i}>{readable(f.evidence.rows).map((k) => <td key={k}>{r[k] ?? "-"}</td>)}</tr>)}</tbody>
                  </table>
                </div>
              )}
              <p className="fine">Against the real project the same request is <code>{f.evidence.http}</code> with the key that every browser receives{f.role === "visitor" ? "" : " and a signed-in session"}.</p>
            </div>
          )}
        </li>
      ))}
    </ul>
    {untried.length > 0 && (
      <div className="open">
        <h3>Not tried ({untried.length})</h3>
        <ul>{[...new Set(untried.map((c) => `${c.table}: ${c.reason}`))].map((x) => <li key={x}>{x}</li>)}</ul>
      </div>
    )}
    {report.questions.length > 0 && (
      <div className="open">
        <h3>A person has to read these</h3>
        {report.questions.map((x) => (
          <label className="tick" key={x.id}>
            <input type="checkbox" checked={answered.includes(x.id)} onChange={(e) => onAnswer(x.id, e.target.checked)} />
            <span><b>{x.title}.</b> {x.why} Tick it when you have.</span>
          </label>
        ))}
      </div>
    )}
  </>;
}
