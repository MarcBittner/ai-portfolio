import { useState } from "react";
import { live } from "./api";
import { Morning } from "./Chart";
import type { Files, Live, Replay, Report, Step } from "./types";
import { answerTime, num, plans, short } from "./view";

interface Props { work: { files: Files; base: Files | null; traffic: number }; report: Report; replay: Replay }
interface Played { name: string; steps: Step[]; out: Live }

const SHORT_NAME: Record<string, string> = {
  cap: "cap", pool: "smaller pool", raise: "higher limit", pooler: "pooler", revert: "revert",
};

export function Rescue({ work, report, replay }: Props) {
  const at = answerTime(replay);
  const ready = plans(report.fixes, at, !!work.base);
  const choices = [...report.fixes.filter((f) => f.files && !f.why_not).map((f) => ({ id: f.id, title: f.title })),
    ...(work.base ? [{ id: "revert", title: "Revert the change" }] : [])];
  const [steps, setSteps] = useState<Step[]>(ready.at(-1)?.steps ?? [{ at, fix: choices[0]?.id ?? "" }]);
  const [played, setPlayed] = useState<Played[]>([]);
  const [shown, setShown] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const play = async (name: string, list: Step[]) => {
    setBusy(true);
    setError("");
    setSteps(list);
    try {
      const out = await live(work.files, work.base, work.traffic, list);
      setPlayed((p) => [...p.filter((x) => x.name !== name), { name, steps: list, out }].slice(-6));
      setShown(name);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const own = (list: Step[]) => play(
    ready.find((p) => JSON.stringify(p.steps) === JSON.stringify(list))?.name
    ?? list.map((s) => `${s.at} ${SHORT_NAME[s.fix] ?? s.fix}`).join(", "), list);
  const edit = (i: number, part: Partial<Step>) => setSteps(steps.map((s, k) => (k === i ? { ...s, ...part } : s)));
  const now = played.find((p) => p.name === shown);

  if (report.verdict.level !== "hold" || !choices.length) return (
    <section><h2>If it is already live: what do you do first?</h2>
      <p className="quiet">{report.verdict.level === "hold" ? "None of the fixes can be written into these files, so there is nothing to rehearse."
        : "These files get through the morning, so there is nothing to rescue. Undo the fix to rehearse the failure."}</p></section>
  );
  return (
    <section id="rescue">
      <h2>If it is already live: what do you do first?</h2>
      <p className="lead">The change went out, and you are at the keyboard at {at}. The same fix can save the morning or hang, depending on
        the order. Play a plan and compare.</p>
      <div className="row">
        {ready.map((p) => <button key={p.name} className={shown === p.name ? "chosen" : ""} disabled={busy}
          onClick={() => play(p.name, p.steps)}>{p.name}</button>)}
      </div>
      <details className="own"><summary>Write your own plan</summary>
        {steps.map((s, i) => (
          <div className="row" key={i}>
            <label>At <input type="time" value={s.at} onChange={(e) => edit(i, { at: e.target.value })} /></label>
            <label>do <select value={s.fix} onChange={(e) => edit(i, { fix: e.target.value })}>
              {choices.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select></label>
            {steps.length > 1 && <button onClick={() => setSteps(steps.filter((_, k) => k !== i))}>Remove</button>}
          </div>
        ))}
        <div className="row">
          {steps.length < 4 && <button onClick={() => setSteps([...steps, { ...steps[steps.length - 1] }])}>Add a step</button>}
          <button className="primary" disabled={busy || steps.some((s) => !s.at)} onClick={() => own(steps)}>Play my plan</button>
        </div>
        <p className="quiet">Each step puts the change plus that one fix on the cluster, in place of the step before.</p>
      </details>
      {error && <p className="error" role="alert">{error}</p>}
      {now && (
        <div className={`card outcome ${now.out.recovered_at ? "ship" : "hold"}`}>
          <h3 aria-live="polite">{now.name}: {now.out.recovered_at
            ? `everybody is served from ${short(now.out.recovered_at)}.` : `no recovery before ${short(now.out.times[now.out.times.length - 1])}.`}</h3>
          <ul>{now.out.steps.map((s, i) => <li key={i}><b>{short(s.at)} {SHORT_NAME[s.fix]}:</b> {s.text}</li>)}
            {now.out.failures.map((f) => <li key={f}>{f}</li>)}</ul>
          <Morning replay={now.out} marks={now.out.steps.map((s) => ({ at: s.at, text: SHORT_NAME[s.fix] }))} />
        </div>
      )}
      {played.length > 0 && (
        <div className="scroll card"><table>
          <thead><tr><th>Plan</th><th>Everybody served from</th><th className="n">Requests with no answer</th><th>Scheduled jobs</th></tr></thead>
          <tbody>
            <tr><td>Do nothing</td><td>{cleanFrom(replay)}</td><td className="n">{num(played[0].out.lost_idle)}</td><td>{jobs(replay)}</td></tr>
            {played.map((p) => (
              <tr key={p.name}><td><button className="link" onClick={() => setShown(p.name)}>{p.name}</button></td>
                <td>{p.out.recovered_at ? short(p.out.recovered_at) : "not this morning"}</td>
                <td className="n">{num(p.out.lost)}</td><td>{jobs(p.out)}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function cleanFrom(r: Replay): string {
  const bad = r.times.map((_, i) => r.refused[i] > 0 || Object.values(r.services).some((s) => s.offered[i] - s.served[i] > s.offered[i] * 0.001 + 1));
  const last = bad.lastIndexOf(true);
  return last === r.times.length - 1 ? "not this morning" : short(r.times[last + 1]);
}

function jobs(r: Replay): string {
  return Object.entries(r.jobs).map(([n, j]) =>
    `${n}: ${j.failed ? "did not finish" : j.started ? `ran from ${short(j.started)}` : "did not start"}`).join("; ") || "none";
}
