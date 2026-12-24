import { useEffect, useState } from "react";
import { call } from "./api";
import type { Memo as Written, Workspace } from "./types";

const WRITING = "Writing… a model can take up to 20 seconds.";

export function Memo({ ws }: { ws: Workspace }) {
  const [reader, setReader] = useState("executive");
  const [memo, setMemo] = useState<{ for: Workspace; reader: string; text: Written } | null>(null);
  const [state, setState] = useState("");
  useEffect(() => setState(""), [ws]);
  const stale = memo && memo.for !== ws;

  const write = async () => {
    setState(WRITING);
    try {
      setMemo({ for: ws, reader, text: await call<Written>("/api/memo", { workspace: ws, reader }) });
      setState("");
    } catch (e) {
      setState((e as Error).message);
    }
  };
  const copy = async (m: Written) => {
    const text = [m.title, m.opening, ...m.items.map((i, n) => `${n + 1}. ${i.heading}\n${i.text}`), m.closing].join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied.");
    } catch {
      setState("This browser did not allow copying. Select the text instead.");
    }
  };

  return (
    <section>
      <h2>Put it in writing</h2>
      <div className="actions">
        <label>
          Reader{" "}
          <select value={reader} onChange={(e) => setReader(e.target.value)}>
            <option value="executive">Executive, two minutes</option>
            <option value="auditor">HIPAA auditor</option>
          </select>
        </label>
        <button className="main" onClick={write} disabled={state === WRITING}>Write the memo</button>
        {memo && !stale && <button onClick={() => copy(memo.text)}>Copy</button>}
        <span role="status">{state}</span>
      </div>
      {stale && <p className="note">The plan changed after this memo. Write it again before you send it.</p>}
      {memo && (
        <article className={stale ? "stale" : ""}>
          <p className="source">{memo.text.source}</p>
          <h3>{memo.text.title}</h3>
          <p>{memo.text.opening}</p>
          <ol>
            {memo.text.items.map((i) => (
              <li key={i.heading}><strong>{i.heading}</strong><p>{i.text}</p></li>
            ))}
          </ol>
          <p>{memo.text.closing}</p>
          {[memo.text.note, ...memo.text.rejected].filter(Boolean).map((r) => <p className="small" key={r}>{r}</p>)}
        </article>
      )}
    </section>
  );
}
