import { useState } from "react";
import { saying, type Base, type Program } from "./api";
import { many } from "./words";

export default function Files({ p, text, original, sql, kinds, run }: { p: Program; text: string; original: string; sql: Record<string, string>; kinds: Base["kinds"]; run: (text: string) => Promise<void> }) {
  const [draft, setDraft] = useState(text);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const go = async (t: string) => { setBusy(true); setProblem(""); try { await run(t); } catch (e) { setProblem(saying(e)); } finally { setBusy(false); } };
  return <section>
    <h2>The files behind it</h2>
    <div className="files">
      <div>
        <label>schema.yml, {many(p.tests, "test")}<textarea rows={22} spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} /></label>
        {problem && <p className="problem" role="alert">{problem}</p>}
        {p.skipped.length > 0 && <p>Not run here: {p.skipped.join("; ")}.</p>}
        <div className="row"><button className="go" disabled={busy || draft === text} onClick={() => void go(draft)}>Run my version</button><button disabled={busy || (draft === original && text === original)} onClick={() => { setDraft(original); void go(original); }}>Back to the first version</button></div>
        <details><summary>Tests you can write here</summary><ul>{kinds.map((k) => <li key={k.kind}><code>{k.kind}</code>{k.arguments.length > 0 && `: ${k.arguments.join(", ")}`}</li>)}</ul>
          <p><code>row_count_change</code> compares with the load before. <code>matches_total</code> compares two sums. The others behave as in dbt and its common packages.</p></details>
      </div>
      <div>{Object.entries(sql).map(([name, body]) => <div key={name}><h3>{name}</h3><pre>{body}</pre></div>)}
        <p>{p.tried} tests were drawn from the good loads and tried. {p.wolf} of them went red on a load that was fine, so they are not offered.</p></div>
    </div>
  </section>;
}
