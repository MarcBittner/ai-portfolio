import { useState } from "react";
import type { Check, Review, Spec } from "./types";
import { sameChecks } from "./view";

type Props = { spec: Spec; review: Review; changed: boolean; onSave: (prompt: string, checks: Check[]) => Promise<void> };

export function Editor({ spec, review, changed, onSave }: Props) {
  const [checks, setChecks] = useState(spec.checks);
  const [prompt, setPrompt] = useState(spec.prompt);
  const [state, setState] = useState<"" | "busy" | string>("");
  const dirty = prompt !== spec.prompt || !sameChecks(checks, spec.checks);
  const edit = (i: number, more: Partial<Check>) => setChecks(checks.map((c, j) => (j === i ? { ...c, ...more } : c)));

  async function save(next: Check[]) {
    setState("busy");
    try {
      await onSave(prompt, next);
      setState("");
    } catch (e) {
      setState((e as Error).message);
    }
  }

  function add() {
    let n = checks.length + 1;
    while (checks.some((c) => c.id === `check_${n}`)) n++;
    setChecks([...checks, { id: `check_${n}`, kind: "goal", weight: 0.1, sql: "SELECT 1" }]);
  }

  return (
    <section>
      <h2>Grader checks</h2>
      <p className="lead">Each check is one SQLite query on the end state that returns 1 or 0. <code>start.</code> before a table name
        reads the untouched data. A goal pays its weight. A guard pays nothing and takes the whole reward when it is broken.
        {changed && " These checks differ from the submitted ones."}</p>
      <div className="editor">
        {checks.map((c, i) => {
          const info = review.checks[c.id];
          return (
            <fieldset key={i}>
              <legend className="sr">Check {c.id}</legend>
              <div className="fields">
                <label>Name<input value={c.id} maxLength={40} onChange={(e) => edit(i, { id: e.target.value })} /></label>
                <label>Kind<select value={c.kind} onChange={(e) => edit(i, { kind: e.target.value as Check["kind"] })}>
                  <option value="goal">goal</option><option value="guard">guard</option></select></label>
                {c.kind === "goal" && <label>Weight<input type="number" min="0.01" step="0.05" value={c.weight || ""}
                  onChange={(e) => edit(i, { weight: Number(e.target.value) })} /></label>}
                <button disabled={checks.length === 1 || state === "busy"} onClick={() => save(checks.filter((_, j) => j !== i))}>Remove {c.id}</button>
              </div>
              <label className="sql">Query<textarea spellCheck={false} rows={Math.max(2, Math.ceil(c.sql.length / 90))} value={c.sql}
                onChange={(e) => edit(i, { sql: e.target.value })} /></label>
              {info?.error && <p className="note bad">{info.error}</p>}
              {info && info.unstated.length > 0 && <p className="note">Asks for "{info.unstated[0]}", which the prompt, the data and the
                tools never mention.</p>}
            </fieldset>
          );
        })}
        <label className="sql">Task prompt<textarea className="plain" rows={4} value={prompt} onChange={(e) => setPrompt(e.target.value)} /></label>
        {prompt !== spec.prompt && <p className="note">A new prompt makes every stored run stale. The agents answered the old one.</p>}
        {state && state !== "busy" && <p className="error" role="alert">Not saved. {state}</p>}
        <p className="acts">
          <button className="main" disabled={!dirty || state === "busy"} onClick={() => save(checks)}>Score the stored runs again</button>
          <button onClick={add}>Add a check</button>
          {dirty && <button onClick={() => { setChecks(spec.checks); setPrompt(spec.prompt); setState(""); }}>Discard edits</button>}
        </p>
      </div>
    </section>
  );
}
