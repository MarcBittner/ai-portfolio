import { useState } from "react";
import { api } from "./api";
import type { State, Verdict } from "./types";
import { metricRows } from "./view";

export function Changes({ proposals, version, reload }: { proposals: State["proposals"]; version: number; reload: () => unknown }) {
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  const [who, setWho] = useState("");
  const [note, setNote] = useState<Record<string, string>>({});

  const evaluate = async (id: string) => {
    const v = await api<Verdict>(`/api/changes/${id}/evaluate`, "POST", {});
    setVerdicts((all) => ({ ...all, [id]: v }));
  };
  const approve = async (id: string) => {
    try {
      await api(`/api/changes/${id}/approve`, "POST", { reviewer: who });
      setNote({ [id]: "Released. Run the agent again to use the new rules." });
      setVerdicts({});
      await reload();
    } catch (e) {
      setNote({ [id]: (e as Error).message });
    }
  };

  return (
    <section>
      <h2>Changes proposed by a coding agent</h2>
      <p className="muted">
        An agent's "tests pass" is not enough to change how patient data or crisis language is handled. Each change is scored
        on labelled cases against the rules in use now (release {version}), then a named person decides.
      </p>
      <div className="proposals">
        {proposals.map((p) => {
          const v = verdicts[p.id];
          return (
            <div key={p.id} className="proposal">
              <h3>{p.title}</h3>
              <p>{p.summary}</p>
              <pre>{p.diff}</pre>
              <button onClick={() => evaluate(p.id)}>Run safety cases</button>
              {v && (
                <>
                  <p className={v.blocked ? "alert" : "done"}>{v.blocked ? `Blocked: ${v.reasons.join("; ")}.` : `Passed all floors on ${v.cases} cases.`}</p>
                  <div className="scroll">
                    <table>
                      <thead><tr><th>Measure</th><th>In use</th><th>Change</th></tr></thead>
                      <tbody>{metricRows(v.current, v.candidate).map((r) => (
                        <tr key={r.name}><td>{r.name}</td><td>{r.now}</td><td className={r.worse ? "bad" : ""}>{r.then}</td></tr>
                      ))}</tbody>
                    </table>
                  </div>
                  {v.candidate.failures.length > 0 && (
                    <details><summary>Failing cases</summary><ul>{v.candidate.failures.map((f) => <li key={f}>{f}</li>)}</ul></details>
                  )}
                  {!v.blocked && (
                    <div className="row">
                      <input aria-label="Approver name" placeholder="Your name" value={who} onChange={(e) => setWho(e.target.value)} />
                      <button onClick={() => approve(p.id)}>Approve release</button>
                    </div>
                  )}
                </>
              )}
              {note[p.id] && <p className="muted">{note[p.id]}</p>}
            </div>
          );
        })}
      </div>
    </section>
  );
}
