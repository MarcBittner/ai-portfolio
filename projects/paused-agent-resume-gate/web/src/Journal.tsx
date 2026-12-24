import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import type { Checked } from "./types";
import { LABEL, readable } from "./view";

export function Journal({ run }: { run: number }) {
  const [text, setText] = useState("");
  const [out, setOut] = useState<Checked | null>(null);
  const [error, setError] = useState("");
  const fail = (e: Error) => { setOut(null); setError(e.message); };
  const load = useCallback(() => call(`/api/runs/${run}/journal`).then((j) => {
    setText(JSON.stringify(j, null, 2));
    setOut(null);
    setError("");
  }, fail), [run]);
  useEffect(() => void load(), [load]);

  function check() {
    setError("");
    let body: unknown;
    try {
      body = JSON.parse(text);
    } catch {
      return fail(new Error(text.trim() ? "This is not valid JSON. Look for a missing comma, quote or bracket"
        : "The box is empty. Paste a journal, or load this run"));
    }
    call<Checked>("/api/check", body).then(setOut, fail);
  }

  return <section>
    <h2>Check your own run</h2>
    <p>Describe your tools and paste your journal. Say for each tool whether it drops repeats by key, for how many hours, and
      whether it can be asked. Nothing you paste is stored.</p>
    <label htmlFor="journal">Run journal (JSON)</label>
    <textarea id="journal" className="code" rows={18} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
    <div className="row"><button className="main" onClick={check}>Check this journal</button>
      <button onClick={load}>Load run {run}</button></div>
    <div aria-live="polite">
      {error && <p className="msg bad">{error}</p>}
      {out && <><h3>{out.worker} for the worker, {out.person} for a person</h3>
        <div className="scroll"><table className="cards"><thead><tr><th>Action</th><th>What may happen</th></tr></thead>
          <tbody>{out.actions.map((a) => <tr key={a.id}><td><span className="id">{a.id}</span><small>{a.tool}</small></td>
            <td className="why"><b className={`v ${a.verdict}`}>{LABEL[a.verdict]}</b><p>{readable(a.reason)}.</p></td></tr>)}</tbody></table></div></>}
    </div>
  </section>;
}
