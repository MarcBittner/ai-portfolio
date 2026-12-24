import { useEffect, useRef, useState } from "react";
import { decide, type Inputs } from "./api";
import type { Analysis, Decision } from "./types";
import { blocks } from "./view";

const bold = (text: string) => text.split(/\*\*(.+?)\*\*/).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));

function Page({ markdown }: { markdown: string }) {
  return (
    <article className="record">
      {blocks(markdown).map((b, i) =>
        b.kind === "h1" ? <h3 className="title" key={i}>{b.text}</h3>
          : b.kind === "h2" ? <h3 key={i}>{b.text}</h3>
            : b.kind === "p" ? <p key={i}>{bold(b.text)}</p>
              : b.kind === "ul" ? <ul key={i}>{b.items.map((t, k) => <li key={k}>{bold(t)}</li>)}</ul>
                : (
                  <div className="scroll" key={i}>
                    <table className="cards">
                      <thead><tr>{b.head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
                      <tbody>{b.rows.map((r, k) => <tr key={k}>{r.map((c, n) => (n ? <td key={n} data-l={b.head[n]}>{c}</td> : <th scope="row" key={n}>{c}</th>))}</tr>)}</tbody>
                    </table>
                  </div>
                ))}
    </article>
  );
}

export function Record({ inputs, a }: { inputs: Inputs; a: Analysis }) {
  const [d, setD] = useState<Decision | null>(null);
  const [state, setState] = useState("");
  const current = useRef(a);
  current.current = a;
  useEffect(() => { setD(null); setState(""); }, [a]);
  async function write() {
    setState("Writing...");
    try {
      const out = await decide(inputs);
      if (current.current === a) { setD(out); setState(""); }
    } catch (e) { if (current.current === a) setState((e as Error).message); }
  }
  const planned = a.changes.length > 0;
  return (
    <section>
      <h2>Decision record</h2>
      <p>For the teams that have to move: the decision, the owner of each change, the new budgets and when to go back.</p>
      <div className="controls">
        <button className="primary" onClick={write} disabled={!planned || state === "Writing..."}>Write decision record</button>
        {d && <a download="decision-record.md" href={`data:text/markdown;charset=utf-8,${encodeURIComponent(d.markdown)}`}>Download as Markdown</a>}
      </div>
      {!planned && <p className="quiet">Tick a change first. The record is about a plan.</p>}
      {state && <p role="status">{state}</p>}
      {d && <>
        <p className="source"><b>Covering note: {d.note.written_by === "model" ? `written by a model (${d.note.source})` : "written by rules, not by a model"}.</b> {d.note.check}. Everything below the note is always written by rules.</p>
        <Page markdown={d.markdown} />
      </>}
    </section>
  );
}
