import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { Editor } from "./Editor";
import { Order, Rules } from "./Order";
import { Timeline } from "./Timeline";
import type { Analysis, Package } from "./types";
import { failStep, runbook } from "./view";

export function App() {
  const [pkg, setPkg] = useState<Package | null>(null);
  const [a, setA] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"submitted" | "planned">("submitted");
  const turn = useRef(0);

  const run = useCallback(async (next: () => Promise<Package> | Package, show?: "submitted" | "planned") => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const p = await next();
      const result = await api.analyze(p);
      if (mine !== turn.current) return;
      setPkg(p);
      setA(result);
      if (show) setMode(show);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);
  const reset = useCallback(() => run(api.getSample, "submitted"), [run]);
  useEffect(() => { void reset(); }, [reset]);

  if (!pkg || !a) {
    return <main><h1>Dual-tunnel cutover planner</h1><p role="status">{error || "Reading the configs."}</p>{error && <button onClick={reset}>Try again</button>}</main>;
  }

  const stops = a.findings.filter((f) => f.severity === "stop");
  const warns = a.findings.filter((f) => f.severity === "warn");
  const fixable = stops.filter((f) => f.fix);
  const fixAll = () => run(() => api.fix(pkg, fixable.map((f) => f.id)), stops.length === fixable.length ? "planned" : undefined);
  const bridge = () => run(() => api.bridge(pkg), "planned");
  const good = a.verdict.call.startsWith("GO");
  const save = () => {
    const url = URL.createObjectURL(new Blob([runbook(a)], { type: "text/plain" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "cutover-runbook.txt" });
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main aria-busy={busy}>
      <header className="row between">
        <div>
          <h1>Dual-tunnel cutover planner</h1>
          <p>
            {pkg.changes.length} pastes change the crypto on {a.sites.length} sites, through an outer and an inner IPsec layer.
            In which order does every site stay up? <span className="quiet">Invented network.</span>
          </p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <div className={`verdict ${good ? "go" : "hold"}`} role="status">
        <div><strong>{a.verdict.call}</strong><p>{a.verdict.text}</p></div>
        {fixable.length > 0 ? <button className="primary" disabled={busy} onClick={fixAll}>{fixable.length > 1 ? `Apply all ${fixable.length} fixes` : "Apply the fix"}</button>
          : good ? <button className="primary" onClick={save}>Download runbook</button> : null}
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <Timeline a={a} mode={mode} setMode={setMode} />

      {a.findings.length > 0 && (
        <section aria-labelledby="h-find">
          <h2 id="h-find">{stops.length ? "Fix before the window: no order can cure these" : "Worth knowing"}</h2>
          <ul className="findings">
            {[...stops, ...warns].map((f) => (
              <li key={f.id} className={f.severity}>
                <div>
                  <h3>{f.title}</h3>
                  <p>{f.detail}</p>
                  {f.lines.map((l, i) => <code key={i}>{l.change} {l.device}&gt; {l.line}</code>)}
                  {f.fix && <p><b>Fix:</b> {f.fix}</p>}
                </div>
                {f.fix && <button disabled={busy} onClick={() => run(() => api.fix(pkg, [f.id]))}>Apply fix</button>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {stops.length === 0 && (
        <Order a={a} pkg={pkg} busy={busy} onBridge={bridge}
          onFail={(id) => run(() => failStep(pkg, a.plan.steps, id), "planned")}
          onEnd={() => run(() => ({ ...pkg, run: null }), "planned")} />
      )}

      <Rules a={a} pkg={pkg} set={(settings) => { const p = { ...pkg, settings }; setPkg(p); void run(() => p); }} />

      <section aria-labelledby="h-tun">
        <h2 id="h-tun">What the tunnels agree on</h2>
        <div className="scroll">
          <table className="wide">
            <thead><tr><th>Path</th><th>Today</th><th>When every change is in</th><th>Fits both layers</th><th>Inner MTU set</th></tr></thead>
            <tbody>
              {a.tunnels.map((t, i) => (
                <tr key={i}>
                  <th scope="row">{t.site} to {t.hub}</th>
                  <td>Outer: {t.before.outer}<br />Inner: {t.before.inner}</td>
                  <td>Outer: {t.after.outer}<br />Inner: {t.after.inner}{!t.after.ok && <><br /><b className="bad">Not usable</b></>}</td>
                  <td>{t.after.room ?? "-"}</td><td>{t.mtu ?? "default"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Editor pkg={pkg} busy={busy} onCheck={(p) => run(() => p, "submitted")} />
      {a.notes.length > 0 && (
        <section aria-labelledby="h-notes"><h2 id="h-notes">Lines the planner did not use</h2><ul>{a.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></section>
      )}
    </main>
  );
}
