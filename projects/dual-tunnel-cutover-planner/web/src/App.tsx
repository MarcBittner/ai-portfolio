import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { Editor } from "./Editor";
import { Order, Rules } from "./Order";
import { Timeline } from "./Timeline";
import type { Analysis, Package } from "./types";
import { failStep, fixLabel, runbook } from "./view";

export function App() {
  const [pkg, setPkg] = useState<Package | null>(null);
  const [a, setA] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"submitted" | "planned">("submitted");
  const turn = useRef(0);
  const answered = useRef<Package | null>(null);
  const edited = useRef(false);
  const top = useRef<HTMLDivElement>(null);
  const order = useRef<HTMLDivElement>(null);
  const [target, setTarget] = useState<{ at: "top" | "order" } | null>(null);
  useEffect(() => { if (target) (target.at === "top" ? top : order).current?.scrollIntoView({ block: "start" }); }, [target]);

  const run = useCallback(async (next: () => Promise<Package> | Package, show?: "submitted" | "planned", at?: "top" | "order") => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const p = await next();
      const result = await api.analyze(p);
      if (mine !== turn.current) return;
      answered.current = p;
      setPkg(p);
      setA(result);
      if (show) setMode(show);
      if (at) setTarget({ at });
    } catch (e) {
      if (mine !== turn.current) return;
      setPkg(answered.current); // rules shown on the page always belong to the answer shown
      setError((e as Error).message);
      setTarget({ at: "top" });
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
  /** The server sends a new package back, so edits nobody checked yet would be lost. */
  const checked = (next: () => Promise<Package> | Package) => () => {
    if (edited.current) throw new Error("You have edits that are not checked yet. Press Check my edits at the end of the page first, or Reset sample data to drop them.");
    return next();
  };
  const fixAll = () => run(checked(() => api.fix(pkg, fixable.map((f) => f.id))), stops.length === fixable.length ? "planned" : undefined, "top");
  const bridge = () => run(checked(() => api.bridge(pkg)), "planned", "top");
  const hubs = new Set(pkg.devices.filter((d) => d.hub).map((d) => d.site)).size;
  const stuck = !stops.length && !a.plan.bridged && a.plan.status !== "complete";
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
            For the engineer who runs the change window at sites behind two IPsec layers, as in CSfC. It reads the gateway
            configs and the planned changes, shows which site loses its link and when, and looks for an order that keeps every site up.
          </p>
          <p className="quiet">
            Loaded: {pkg.changes.length} changes for {pkg.devices.length} gateways at {a.sites.length} sites and {hubs} {hubs === 1 ? "hub" : "hubs"}. The sample network is invented.
          </p>
        </div>
        <button disabled={busy} onClick={reset}>Reset sample data</button>
      </header>

      <div ref={top} className={`verdict ${good ? "go" : "hold"}`} role="status">
        <div><strong>{a.verdict.call}</strong><p>{a.verdict.text}</p></div>
        {fixable.length > 0 ? <button className="primary" disabled={busy} onClick={fixAll}>{fixLabel(fixable.length)}</button>
          : stuck ? <button className="primary" disabled={busy} onClick={bridge}>Bridge the hubs</button>
          : good ? <button className="primary" disabled={busy} onClick={save}>Download runbook</button> : null}
      </div>
      {error && <p className="error" role="alert"><b>{error}</b><br />The result shown is for the last package that was checked.</p>}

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
                {f.fix && <button disabled={busy} onClick={() => run(checked(() => api.fix(pkg, [f.id])), stops.length === 1 ? "planned" : undefined, stops.length === 1 && f.severity === "stop" ? "top" : undefined)}>Apply fix</button>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {stops.length === 0 && (
        <div ref={order}><Order a={a} pkg={pkg} busy={busy} stuck={stuck}
          onFail={(id) => run(() => failStep(pkg, a.plan.steps, id), "planned", "order")}
          onEnd={() => run(() => ({ ...pkg, run: null }), "planned", "order")} /></div>
      )}

      <Rules a={a} pkg={pkg} set={(settings) => { const p = { ...pkg, settings }; setPkg(p); void run(() => p); }} />

      <section aria-labelledby="h-tun">
        <h2 id="h-tun">What the tunnels agree on</h2>
        <p className="note">Target: the CNSA 1.0 values, which are AES-256-GCM, SHA-384 and group 15, 16 or 20. The post-quantum key exchange of CNSA 2.0 is not modelled.</p>
        <div className="scroll">
          <table className="wide stack">
            <thead><tr><th>Path</th><th>Today</th><th>When every change is in</th><th>Fits both layers</th><th>Inner MTU set at the site</th></tr></thead>
            <tbody>
              {a.tunnels.map((t, i) => (
                <tr key={i}>
                  <th scope="row">{t.site} to {t.hub}</th>
                  <td data-label="Today">Outer: {t.before.outer}<br />Inner: {t.before.inner}</td>
                  <td data-label="When every change is in">Outer: {t.after.outer}<br />Inner: {t.after.inner}{!t.after.ok && <><br /><b className="bad">Not usable</b></>}</td>
                  <td data-label="Fits both layers">{t.after.room ? `${t.after.room} bytes` : "-"}</td><td data-label="Inner MTU set at the site">{t.mtu ?? "default"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Editor pkg={pkg} busy={busy} onDirty={(d) => { edited.current = d; }} onCheck={(p) => run(() => p, "submitted", "top")} />
      {a.notes.length > 0 && (
        <section aria-labelledby="h-notes"><h2 id="h-notes">Lines the planner did not use</h2><ul>{a.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></section>
      )}
    </main>
  );
}
