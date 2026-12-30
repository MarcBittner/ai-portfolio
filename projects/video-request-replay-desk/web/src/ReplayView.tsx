import { useEffect, useState } from "react";
import { api, type Flags, type Replay } from "./api";
import type { Command } from "./App";
import { chance } from "./view";

type Props = { labels: Record<string, string>; candidate: Flags; setCandidate: (f: Flags) => void; command: Command };

const FULL: Flags = { carry_brief: true, fit_by_words: true, recover: true, punchy_hooks: false };
const PRESETS: Record<string, [Flags, number]> = {
  small: [{ carry_brief: false, fit_by_words: true, recover: false, punchy_hooks: false }, 12],
  large: [FULL, 96],
  hooks: [{ carry_brief: false, fit_by_words: false, recover: false, punchy_hooks: true }, 96],
};

export default function ReplayView({ labels, candidate, setCandidate, command }: Props) {
  const [count, setCount] = useState(96);
  const [result, setResult] = useState<Replay | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(flags: Flags, n: number) {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.replay(flags, n));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const preset = PRESETS[command.name];
    if (preset) {
      setCandidate(preset[0]);
      setCount(preset[1]);
      void run(preset[0], preset[1]);
    }
  }, [command]);

  const changed = result?.rows.filter((r) => r.live !== r.candidate) ?? [];

  return (
    <section>
      <h2>Candidate B against the live agent</h2>
      <fieldset>
        <legend>What B changes</legend>
        {Object.entries(labels).map(([key, text]) => (
          <label key={key} className="tick">
            <input type="checkbox" checked={!!candidate[key]} onChange={(e) => { setCandidate({ ...candidate, [key]: e.target.checked }); setResult(null); }} />
            {text}
          </label>
        ))}
      </fieldset>
      <label className="narrow"><span>Sessions to replay</span>
        <select value={count} onChange={(e) => { setCount(Number(e.target.value)); setResult(null); }}>
          {[6, 12, 24, 48, 96, 192].map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <button className="main" disabled={busy} onClick={() => run(candidate, count)}>{busy ? "Replaying…" : "Replay the sessions"}</button>
      {error && <p className="error" role="alert">{error}</p>}

      {result && (
        <>
          <div className={`verdict ${result.decision === "Do not release" ? "bad" : result.decision === "Not proven yet" ? "unsure" : "good"}`}>
            <h2>{result.decision}</h2>
            <p>{result.why}</p>
          </div>
          <div className="scroll">
            <table>
              <thead><tr><th>Measure ({result.count} sessions)</th><th>Live</th><th>B</th><th>Fixed</th><th>Broke</th><th>Reading</th></tr></thead>
              <tbody>
                {[result.overall, ...result.checks].map((c) => (
                  <tr key={c.key}>
                    <th scope="row">{c.name}</th><td>{c.live}</td><td>{c.candidate}</td><td>{c.fixed}</td><td>{c.broke}</td>
                    <td><b>{c.verdict}</b><br /><small>{chance(c)}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="meta">Fixed: failed live, passes with B. Broke: the reverse. Chance: how often a coin would split the changed sessions this unevenly (exact sign test); under 5% counts as a real difference. Sessions that did not change say nothing either way.</p>
          <details>
            <summary>Sessions whose result changed ({changed.length})</summary>
            <ul className="said">
              {changed.map((r) => (
                <li key={r.id}><b>{r.id}</b> {r.candidate ? "fixed" : "broke"}: {r.messages.join(" → ")}</li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
