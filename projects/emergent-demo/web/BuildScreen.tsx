import { useEffect, useRef, useState } from "react";
import { toTsx } from "./core/codegen";
import { Preview } from "./Preview";
import { SIGNUP_PROMPT, useWorkbench } from "./store";

export const GUIDED = [
  { id: "g-signup", text: SIGNUP_PROMPT },
  { id: "g-products", text: "Add a products table" },
  { id: "g-carousel", text: "Add a carousel of featured items" },
  { id: "g-delete", text: "Add a delete icon button" },
  { id: "g-yellow", text: "Make the button yellow" },
  { id: "g-landing", text: 'Add a landing page with the headline "Ship your idea this week"' },
];

const BREAK = [
  { id: "x-hex", text: "Make the button #ff00ff" },
  { id: "x-red", text: "Make the button red" },
  { id: "x-booking", text: "Add a booking form" },
  { id: "x-crm", text: "Add a CRM table" },
  { id: "x-dashboard", text: "Add a dashboard" },
];

export function BuildScreen() {
  const { page, steps, past, streaming, run, undo, reset } = useWorkbench();
  const [prompt, setPrompt] = useState("");
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = log.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [steps.length]);

  const submit = (p: string) => {
    if (p.trim()) void run(p);
    setPrompt("");
  };

  return (
    <div className="grid" data-t="build">
      <section className="panel">
        <h2>Agent session</h2>
        <form onSubmit={(e) => { e.preventDefault(); submit(prompt); }} className="row">
          <input aria-label="Describe a change" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Describe a screen or a change" />
          <button type="submit" className="go" disabled={streaming}>Generate</button>
        </form>
        <p className="label">Guided prompts</p>
        <div className="chips">
          {GUIDED.map((g) => (
            <button key={g.id} id={g.id} className="chip" disabled={streaming} onClick={() => submit(g.text)}>{g.text}</button>
          ))}
        </div>
        <p className="label">Try to break the rules</p>
        <div className="chips">
          {BREAK.map((g) => (
            <button key={g.id} id={g.id} className="chip" disabled={streaming} onClick={() => submit(g.text)}>{g.text}</button>
          ))}
        </div>
        <div className="row">
          <button onClick={undo} disabled={!past.length || streaming}>Undo</button>
          <button onClick={reset} disabled={streaming}>Reset</button>
        </div>
        <h3>Step log</h3>
        <div className="steps" role="log" aria-label="Agent step log" ref={log} tabIndex={0}>
          <ol>
            {steps.length === 0 && <li className="skipped">No steps yet. Press a guided prompt.</li>}
            {steps.map((s) => (
              <li key={s.id} className={s.kind}>
                <b>{s.kind}</b> {s.text}
                {s.reason && <div className="why">{s.reason}</div>}
              </li>
            ))}
          </ol>
        </div>
      </section>
      <section className="panel">
        <h2>Live preview</h2>
        <Preview />
        <details>
          <summary>Generated TSX for this tree</summary>
          <pre className="code" tabIndex={0}>{toTsx(page)}</pre>
        </details>
      </section>
    </div>
  );
}
