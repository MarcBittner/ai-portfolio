import { useState } from "react";
import type { Arm, Flag, Release } from "../../src/types";

const share = (n: number, d: number) => (d ? `${((100 * n) / d).toFixed(1)}%` : "-");
const LABEL = { broken: "Broken", healthy: "Healthy", waiting: "Not enough data" };

function Chart({ series }: { series: Release["series"] }) {
  const max = Math.max(0.05, ...[...series.on, ...series.off].map((v) => v ?? 0));
  const points = (values: (number | null)[]) =>
    values
      .map((v, i) => (v === null ? null : `${((i + 0.5) * 240) / values.length},${58 - (v / max) * 54}`))
      .filter(Boolean)
      .join(" ");
  return (
    <figure>
      <figcaption>
        Errors, last 2 minutes (top = {(max * 100).toFixed(0)}%). <span className="key on">with feature</span>{" "}
        <span className="key off">without</span>
      </figcaption>
      <svg viewBox="0 0 240 60" preserveAspectRatio="none" role="img" aria-label="error rate over time">
        <polyline className="off" points={points(series.off)} />
        <polyline className="on" points={points(series.on)} />
      </svg>
    </figure>
  );
}

export function FlagCard({ flag, release, change }: {
  flag: Flag;
  release: Release;
  change: (patch: { enabled?: boolean; percent?: number }) => void;
}) {
  const [draft, setDraft] = useState<number | null>(null);
  const { on, off } = release.arms;
  const commit = () => {
    if (draft !== null) change({ percent: draft });
    setDraft(null);
  };
  const rows: [string, (a: Arm) => string][] = [
    ["Users, last minute", (a) => String(a.users)],
    ["Hit an error", (a) => share(a.errored, a.users)],
    ["Slowest 5% wait (p95)", (a) => (a.p95 === null ? "-" : `${a.p95} ms`)],
    ["Bought something", (a) => share(a.buyers, a.users)],
  ];
  return (
    <article className={`card ${release.health}`} data-flag={flag.key}>
      <h2>{flag.name}</h2>
      <code>{flag.key}</code>
      <span className="pill">{LABEL[release.health]}</span>
      <p className="verdict">{release.healthText}</p>
      <p className="usage">{release.usageText}</p>
      {!flag.enabled && <p className="note">The flag is off. These figures cover the last minute, so they drain away.</p>}
      <div className="controls">
        <button onClick={() => change({ enabled: !flag.enabled })}>{flag.enabled ? "Turn off" : "Turn on"}</button>
        <label>
          Rollout {flag.enabled ? `${draft ?? flag.percent}%` : "off"}
          <input
            type="range" min="0" max="100" step="5" aria-label={`Rollout for ${flag.name}`}
            value={draft ?? flag.percent} disabled={!flag.enabled}
            onChange={(e) => setDraft(Number(e.target.value))} onPointerUp={commit} onKeyUp={commit}
          />
        </label>
      </div>
      <div className="scroll">
        <table>
          <thead><tr><th></th><th>With</th><th>Without</th></tr></thead>
          <tbody>
            {rows.map(([name, value]) => (
              <tr key={name}><th>{name}</th><td>{value(on)}</td><td>{value(off)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <Chart series={release.series} />
    </article>
  );
}
