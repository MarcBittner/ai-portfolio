import { useState } from "react";
import { fixesFor, type Fix } from "../core/actions.js";
import {
  CRASH_FREE_FLOOR,
  FLOW_DROP_HOLD,
  PLATFORM_LABEL,
  evaluate,
  nextStage,
  promote,
  type Platform,
  type Release,
} from "../core/gate.js";
import { sampleReleases } from "../core/sample.js";

const VERDICT = { promote: "Ready to widen", hold: "Hold", halt: "Halt rollout", done: "Fully rolled out" } as const;

export function App() {
  const [releases, setReleases] = useState(sampleReleases);
  const [selected, setSelected] = useState<Platform>("android");
  const [log, setLog] = useState<string[]>([]);

  const release = releases.find((r) => r.platform === selected)!;
  const { decision, findings } = evaluate(release);
  const update = (next: Release, line: string) => {
    setReleases(releases.map((r) => (r.platform === next.platform ? next : r)));
    const after = evaluate(next).decision;
    setLog([`${PLATFORM_LABEL[next.platform]} ${next.version}: ${line} Now: ${VERDICT[after]}.`, ...log]);
  };
  const fix = (f: Fix) => update(f.apply(release), f.result);

  return (
    <main>
      <header>
        <div>
          <h1>Client release health</h1>
          <p>Live auctions and collecting app on iOS, Android and web. Should each rollout go wider, wait or stop? All data is invented.</p>
        </div>
        <button onClick={() => { setReleases(sampleReleases()); setSelected("android"); setLog([]); }}>Reset sample data</button>
      </header>

      <section className="platforms" aria-label="Platforms">
        {releases.map((r) => {
          const e = evaluate(r);
          return (
            <button key={r.platform} className={`card ${e.decision}`} aria-pressed={r.platform === selected} onClick={() => setSelected(r.platform)}>
              <span className="name">{PLATFORM_LABEL[r.platform]} {r.version}</span>
              <span className="verdict">{VERDICT[e.decision]}</span>
              <span>at {r.stage}% of users · crash-free {r.crashFree.toFixed(2)}%</span>
              <span className="bar"><i style={{ width: `${r.stage}%` }} /></span>
            </button>
          );
        })}
      </section>

      <div className="columns">
        <section className="panel">
          <h2>{PLATFORM_LABEL[selected]}: why “{VERDICT[decision]}”</h2>
          {findings.length === 0 && <p>Every gate passes.</p>}
          <ul className="findings">
            {findings.map((f, i) => (
              <li key={i} className={f.level}>
                <b>{f.signal}</b> {f.detail}
                <small>{f.owner}</small>
              </li>
            ))}
          </ul>
          <div className="actions">
            {fixesFor(release).map((f) => (
              <button key={f.id} onClick={() => fix(f)}>{f.label}</button>
            ))}
            <button
              className="primary"
              disabled={decision !== "promote"}
              onClick={() => update(promote(release), `Widened to ${nextStage(release.stage)}%.`)}
            >
              {release.stage === 100 ? "At 100%" : `Widen to ${nextStage(release.stage)}%`}
            </button>
          </div>
        </section>

        <section className="panel">
          <h2>{PLATFORM_LABEL[selected]}: critical flows</h2>
          <table>
            <thead><tr><th>Flow</th><th>Success</th><th>Last release</th><th>p95 / budget</th></tr></thead>
            <tbody>
              {release.flows.map((f) => (
                <tr key={f.name}>
                  <td>{f.name}</td>
                  <td className={f.baseline - f.success >= FLOW_DROP_HOLD ? "bad" : ""}>{f.success.toFixed(2)}%</td>
                  <td>{f.baseline.toFixed(2)}%</td>
                  <td className={f.p95Ms > f.p95BudgetMs ? "bad" : ""}>{f.p95Ms} / {f.p95BudgetMs} ms</td>
                </tr>
              ))}
              <tr>
                <td>Crash-free sessions</td>
                <td className={release.crashFree < CRASH_FREE_FLOOR ? "bad" : ""}>{release.crashFree.toFixed(2)}%</td>
                <td colSpan={2}>floor {CRASH_FREE_FLOOR}%</td>
              </tr>
            </tbody>
          </table>
          <h3>Required checks</h3>
          <ul className="checks">
            {release.checks.map((c) => (
              <li key={c.name} className={c.status === "passed" ? "" : "bad"}>{c.name}: {c.status}</li>
            ))}
          </ul>
        </section>
      </div>

      <section className="panel">
        <h2>Release log</h2>
        {log.length === 0 ? <p>No actions yet.</p> : <ol reversed>{log.map((l, i) => <li key={log.length - i}>{l}</li>)}</ol>}
      </section>
    </main>
  );
}
