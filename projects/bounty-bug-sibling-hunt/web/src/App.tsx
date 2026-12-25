import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Code, Proof } from "./Evidence";
import type { Change, State } from "./types";
import { byUrgency, headline, nextStep, STEP_TEXT, VERDICT_TEXT } from "./view";

const GROUPS: [Change["group"], string][] = [
  ["reads", "Reads that count"],
  ["follow", "Follow the id"],
  ["guard", "An access check"],
];

export function App() {
  const [state, setState] = useState<State>();
  const [open, setOpen] = useState("forward_thread");
  const [openPull, setOpenPull] = useState<number>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const detail = useRef<HTMLElement>(null);

  async function act(name: string, path: string, method = "POST", body?: unknown) {
    setBusy(name);
    setError("");
    try {
      setState(await call(path, method, body));
    } catch (e) {
      setError((e as Error).message);
      if (state) call("/api/state", "GET").then(setState, () => undefined);
    } finally {
      setBusy("");
    }
  }
  useEffect(() => void act("load", "/api/state", "GET"), []);

  if (!state) return (
    <main>
      <p role="status" className="loading">{error || "Loading the agent tools…"}</p>
      {error && <button disabled={!!busy} onClick={() => act("load", "/api/state", "GET")}>Try again</button>}
    </main>
  );

  const { score, rule, report, widened, gate } = state;
  const tool = state.tools.find((t) => t.name === open) ?? state.tools[0];
  const step = nextStep(state);
  const look = (name: string) => (step === name ? "" : "quiet");
  const caughtOpen = state.tools.filter((t) => t.verdict === "caught").length;
  const show = (name: string) => {
    setOpen(name);
    if (matchMedia("(max-width: 900px)").matches) requestAnimationFrame(() => detail.current?.scrollIntoView());
  };
  const toggle = (id: string) =>
    act("rule", "/api/rule", "PUT", { on: rule.on.includes(id) ? rule.on.filter((r) => r !== id) : [...rule.on, id] });

  return (
    <main>
      <header>
        <strong>Sibling hunt</strong>
        <span>For product security: use one bounty fix to find the other copies of the bug</span>
        <button className="quiet" disabled={!!busy} onClick={() => { setOpenPull(undefined); setOpen("forward_thread"); act("reset", "/api/reset"); }}>
          Reset sample data
        </button>
      </header>

      <section className="lead">
        <div>
          <h1 className={score.open ? "bad" : "good"}>{headline(state)}</h1>
          <p>
            Bounty report BB-417: a researcher ran the agent tool <code>{report.tool}</code> on another company's document
            id. The tool read it with the agent's own identity, which can open everything, and handed over the text.
          </p>
          <p>
            A detection rule drafted from the fix reads the code of the other tools for the same bug. An attack run against
            each tool shows what the rule misses.
          </p>
        </div>
        <figure>
          <figcaption>The fix that closed the report</figcaption>
          <div className="code"><pre>{report.diff.map((d) => <span key={d} className={d[0] === "-" ? "row del" : "row add"}>{d + "\n"}</span>)}</pre></div>
        </figure>
      </section>

      <section className="bar" aria-label="Next steps">
        <p><b>Rule catches {score.caught} of {score.known}</b> known leaks<small>{STEP_TEXT[step]}</small></p>
        <button className={look("widen")} disabled={!!busy || (score.caught === score.known && rule.knows_report)} onClick={() => act("widen", "/api/widen")}>
          {busy === "widen" ? "Widening…" : "Widen the rule"}
        </button>
        <button className={look("fix")} disabled={!!busy || !caughtOpen} onClick={() => act("fix", "/api/fix")}>Fix caught leaks ({caughtOpen})</button>
        <button className={look("gate")} disabled={!!busy} onClick={() => act("gate", "/api/gate", "POST", { on: !gate })}>
          {gate ? "Turn off merge check" : "Turn on merge check"}
        </button>
      </section>
      <div aria-live="polite">{error && <p className="error">{error}</p>}</div>

      {widened && (
        <section className="widened">
          <p>
            <b className="source">{widened.source === "model" ? "Proposed by a model" : "Rule-based answer"}</b> {widened.note}
          </p>
          {widened.changes.length > 0 && (
            <ul>{widened.changes.map((c) => <li key={c.id}><b>{c.label}</b>: {c.why}</li>)}</ul>
          )}
        </section>
      )}

      <div className="split">
        <section>
          <h2>Agent tools</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Tool</th><th>Result</th><th>Rule</th><th>Attack</th></tr></thead>
              <tbody>
                {byUrgency(state.tools).map((t) => (
                  <tr key={t.name} className={t.name === tool.name ? "on" : ""} onClick={() => show(t.name)}>
                    <td><button className="link" aria-pressed={t.name === tool.name}>{t.name}</button> <small>{t.product}</small></td>
                    <td><span className={`tag ${t.verdict.replace(/ /g, "-")}`}>{VERDICT_TEXT[t.verdict]}</span></td>
                    <td>{t.findings.length ? "flagged" : "silent"}</td>
                    <td className={t.attack.leaks ? "bad" : ""}>{t.attack.leaks ? "leaks" : "held"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section ref={detail} className="detail">
          <h2><code>{tool.name}</code></h2>
          {tool.needs.length > 0 && (
            <div className="why">
              <b>Why the rule missed it</b>
              <ul>{tool.needs.map((n) => <li key={n.id}>{n.why}</li>)}</ul>
            </div>
          )}
          {tool.verdict === "check by hand" && (
            <p className="why">{tool.note} Leave it, or let the tool read as the user and the flag goes away.</p>
          )}
          <Code {...tool} />
          <Proof {...tool} />
          {tool.findings.length > 0 && (
            <button disabled={!!busy} onClick={() => act("fix", `/api/tools/${tool.name}/fix`)}>Read as the user instead</button>
          )}
        </section>
      </div>

      <section>
        <h2>Pull requests waiting</h2>
        <p className="hint">{gate
          ? "The rule reads each waiting pull request. A flagged one cannot merge."
          : "The merge check is off, so nothing looks for this bug here."}</p>
        <ul className="pulls">
          {state.pulls.map((p) => (
            <li key={p.number}>
              <div className="pull">
                <span className={`tag ${p.verdict.replace(/ /g, "-")}`}>{p.verdict}</span>
                <span className="title"><b>#{p.number}</b> {p.title}</span>
                <button className="quiet" aria-expanded={openPull === p.number}
                  onClick={() => setOpenPull(openPull === p.number ? undefined : p.number)}>
                  {openPull === p.number ? "Hide code" : "Show code"}
                </button>
                {p.verdict === "blocked" && (
                  <button disabled={!!busy} onClick={() => act("pull", `/api/pulls/${p.number}/safe-read`)}>Push the safe read</button>
                )}
              </div>
              {openPull === p.number && <div className="split"><Code {...p} /><Proof {...p} /></div>}
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>The rule</h2>
        <p className="hint">Change it by hand and the tools above are scanned again.</p>
        <div className="rule">
          {GROUPS.map(([group, title]) => (
            <fieldset key={group} disabled={!!busy}>
              <legend>{title}</legend>
              {rule.changes.filter((c) => c.group === group).map((c) => (
                <label key={c.id}>
                  <input type="checkbox" checked={rule.on.includes(c.id)} onChange={() => toggle(c.id)} /> {c.label}
                </label>
              ))}
            </fieldset>
          ))}
        </div>
      </section>
      <footer>The tools, companies and reports are invented. What you change is seen in this tab only.</footer>
    </main>
  );
}
