import { useState } from "react";
import { audit } from "./core/audit";
import { toTsx } from "./core/codegen";
import { Renderer } from "./Renderer";
import { PerfLab } from "./PerfLab";
import { useNet } from "./api";
import { useWorkbench } from "./store";

const GUIDED = [
  "Add a sign-up form with email and password and a button that says \"Create account\"",
  "Make the button yellow",
  "Make the button red",
  "Add a delete icon button",
  "Add a products table",
  "Add a carousel of featured items",
];

type Tab = "audit" | "code" | "data" | "perf";

export function App() {
  const { page, steps, past, published, run, fix, undo, publish, reset } = useWorkbench();
  const [prompt, setPrompt] = useState("");
  const [tab, setTab] = useState<Tab>("audit");
  const net = useNet();
  const findings = audit(page);

  const submit = (p: string) => {
    if (p.trim()) run(p);
    setPrompt("");
  };

  return (
    <div className="shell">
      <header>
        <h1>Generated UI workbench</h1>
        <p className="muted">
          An agent turns plain language into a component tree. The tree is checked against the design system, rendered by one typed React
          renderer, audited for accessibility, and only then can it be published. Offline rules planner: no model call, no signup, sample data only.
        </p>
      </header>
      <div className="grid">
        <section className="panel">
          <h2>1. Ask</h2>
          <form onSubmit={(e) => { e.preventDefault(); submit(prompt); }} className="row">
            <input aria-label="Describe a change" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Describe a screen or a change" />
            <button type="submit" className="go">Generate</button>
          </form>
          <div className="chips">
            {GUIDED.map((g) => (
              <button key={g} className="chip" onClick={() => submit(g)}>{g}</button>
            ))}
          </div>
          <div className="row">
            <button onClick={undo} disabled={!past.length}>Undo</button>
            <button onClick={reset}>Reset</button>
          </div>
          <ol className="steps" aria-label="Agent steps">
            {steps.map((s, i) => (
              <li key={i} className={s.result}>
                <b>{s.result}</b> {s.note}
                {s.reason && <div className="why">{s.reason}</div>}
              </li>
            ))}
          </ol>
        </section>

        <section className="panel">
          <h2>2. Preview</h2>
          <div className="preview" data-testid="preview">
            {page.children.length ? <Renderer node={page} /> : <p className="muted">Nothing yet. Press the first guided prompt.</p>}
          </div>
          <div className="row">
            <button className="go" disabled={findings.length > 0 || !page.children.length} onClick={publish}>Publish</button>
            <span role="status">
              {published ? "Published: passed the audit gate." : findings.length ? `Publish is blocked: ${findings.length} accessibility finding${findings.length > 1 ? "s" : ""}.` : page.children.length ? "Audit clean." : ""}
            </span>
          </div>
        </section>

        <section className="panel wide">
          <div className="row tabs" role="tablist">
            {(["audit", "code", "data", "perf"] as Tab[]).map((t) => (
              <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "tab on" : "tab"} onClick={() => setTab(t)}>
                {{ audit: "Accessibility gate", code: "Generated TSX", data: "Data layer", perf: "Performance" }[t]}
              </button>
            ))}
          </div>
          {tab === "audit" && (
            <ul className="findings">
              {findings.length === 0 && <li>No findings.</li>}
              {findings.map((f, i) => (
                <li key={i}>
                  <b>{f.rule}</b> on {f.nodeId}: {f.message}
                  {f.fix && <button onClick={() => fix(f.fix!)}>Apply fix</button>}
                </li>
              ))}
            </ul>
          )}
          {tab === "code" && <pre className="code">{toTsx(page)}</pre>}
          {tab === "data" && (
            <div>
              <p className="muted">
                A table bound to <code>products</code> reads <code>/api/products</code> through React Query with a 60 s stale time. Add the table, remove it
                (Undo), add it again: the second render comes from the cache and makes no request.
              </p>
              <table className="stat">
                <tbody>
                  <tr><th>Network fetches</th><td data-testid="fetches">{net.fetches}</td></tr>
                  <tr><th>Renders served from cache</th><td data-testid="hits">{net.cacheHits}</td></tr>
                  <tr><th>Last fetch</th><td>{net.ms ? `${net.ms} ms` : "-"}</td></tr>
                </tbody>
              </table>
            </div>
          )}
          {tab === "perf" && <PerfLab />}
        </section>
      </div>
    </div>
  );
}
