import { useEffect, useState } from "react";
import { api, type Check, type Flags, type Plan, type Scene } from "./api";
import { SAMPLE, type Command } from "./App";
import { score } from "./view";

const FIX: Flags = { carry_brief: true, fit_by_words: true, recover: true };

type Props = { labels: Record<string, string>; candidate: Flags; command: Command };

export default function Make({ labels, candidate, command }: Props) {
  const [request, setRequest] = useState(SAMPLE);
  const [follow, setFollow] = useState("");
  const [messages, setMessages] = useState<string[]>([]);
  const [version, setVersion] = useState<"A" | "B">("A");
  const [plan, setPlan] = useState<Plan | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [checks, setChecks] = useState<Check[]>([]);
  const [edited, setEdited] = useState(false);
  const [used, setUsed] = useState<Flags>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function make(next: string[], v: "A" | "B", flags: Flags = v === "B" ? candidate : {}) {
    setBusy(true);
    setError("");
    try {
      const done = await api.plan(next, flags);
      setMessages(next);
      setVersion(v);
      setUsed(flags);
      setPlan(done);
      setScenes(done.scenes);
      setChecks(done.checks);
      setEdited(false);
      setFollow("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function recheck() {
    setError("");
    try {
      setChecks((await api.check(plan!.asked, scenes)).checks);
      setEdited(false);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    if (command.name === "plan") { setRequest(SAMPLE); void make([SAMPLE], "A"); }
    if (command.name === "shorter") void make([SAMPLE, "Make it shorter."], "A");
    if (command.name === "fix") void make([SAMPLE, "Make it shorter."], "B", FIX);
  }, [command]);

  return (
    <div className="cols">
      <section>
        <h2>Request</h2>
        <label><span>What should the video be?</span>
          <textarea rows={3} maxLength={600} value={request} onChange={(e) => setRequest(e.target.value)} />
        </label>
        <p className="meta">The reader understands: a length in seconds or minutes, "about …", "cover …" or "mention …", "no …", "in Spanish", "vertical".</p>
        <label><span>Agent version</span>
          <select value={version} onChange={(e) => { const v = e.target.value as "A" | "B"; setVersion(v); if (messages.length) void make(messages, v); }}>
            <option value="A">A: the live agent</option>
            <option value="B">B: the candidate (set on the replay screen)</option>
          </select>
        </label>
        <button className="main" disabled={busy || request.trim().length < 3} onClick={() => make([request], version)}>Plan the video</button>
        {error && <p className="error" role="alert">{error}</p>}

        {plan && (
          <>
            <h2>Checks: {score(checks)}</h2>
            <ul className="checks">
              {checks.map((c) => (
                <li key={c.key} className={c.passed ? "pass" : "fail"}>
                  <b>{c.passed ? "Pass" : "Fail"}</b> {c.name} <small>{c.detail}</small>
                </li>
              ))}
            </ul>
            <p className="meta">Not judged, because code cannot decide it: {plan.not_judged.join("; ").toLowerCase()}.</p>

            <h2>Follow up</h2>
            <ol className="said">{messages.map((m, i) => <li key={i}>{m}</li>)}</ol>
            <label><span>Change the video</span>
              <input value={follow} maxLength={600} placeholder="Make it shorter. / Switch it to Spanish." onChange={(e) => setFollow(e.target.value)} />
            </label>
            <button disabled={busy || follow.trim().length < 3 || messages.length >= 8} onClick={() => make([...messages, follow], version)}>Send change</button>
          </>
        )}
      </section>

      <section>
        <h2>Storyboard{plan ? `: version ${version}` : ""}</h2>
        {!plan && <p>No plan yet. Press Plan the video, or start the tour.</p>}
        {edited && <p className="notice">You edited a script. <button onClick={recheck}>Check my edit</button></p>}
        {scenes.map((s, i) => (
          <article key={i} className="scene">
            <h3>{i + 1}. {s.title}</h3>
            <p className="meta">{s.avatar} · {s.voice ?? "no voice"} · {s.visual}</p>
            <textarea aria-label={`Script of scene ${i + 1}`} rows={6} maxLength={2000} value={s.script}
              onChange={(e) => { setScenes(scenes.map((x, j) => (j === i ? { ...x, script: e.target.value } : x))); setEdited(true); }} />
          </article>
        ))}
        {plan && (
          <details>
            <summary>Tool calls ({plan.trace.length}){plan.trace.some((c) => !c.ok) ? ", with an error" : ""}</summary>
            <ol className="trace">
              {plan.trace.map((c, i) => (
                <li key={i} className={c.ok ? "" : "fail"}><b>{c.tool}</b> <small>turn {c.turn}</small><br />{c.given} → {c.got}</li>
              ))}
            </ol>
            <p className="meta">Flags in this run: {Object.entries(used).filter(([, on]) => on).map(([k]) => labels[k] ?? k).join("; ") || "none"}.</p>
          </details>
        )}
      </section>
    </div>
  );
}
