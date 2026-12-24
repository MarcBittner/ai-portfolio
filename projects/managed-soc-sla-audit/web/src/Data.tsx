import { useState } from "react";
import type { Sample, State } from "./types";

type Files = Pick<State, "contract" | "cases" | "events">;
const PARTS: { key: keyof Files; label: string; help: string }[] = [
  { key: "contract", label: "Contract terms (YAML)", help: "Limits, targets, credits and the four clauses." },
  { key: "cases", label: "Monthly report (CSV)", help: "One line per case. Severity is the one the alert was raised with." },
  { key: "events", label: "Event log (CSV)", help: "Their ticket history and your SIEM, pager and phone records in one list. Every time needs a time zone." },
];

export function Data({ state, sample, use }: { state: State; sample: Sample; use: (f: Files) => Promise<string> }) {
  const [draft, setDraft] = useState<Files>({ contract: state.contract, cases: state.cases, events: state.events });
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const pick = async (key: keyof Files, file?: File) => {
    if (!file) return;
    if (file.size > 2_000_000) return setProblem(`${file.name} is larger than 2 MB.`);
    const text = await file.text();
    setProblem("");
    setDraft((d) => ({ ...d, [key]: text }));
  };
  return (
    <section>
      <h2>Audit your own month</h2>
      <p>Edit the sample, paste your own, or open a file. It stays in this browser and travels with each request. The server
        keeps nothing.</p>
      {PARTS.map((p) => (
        <label className="block" key={p.key}>{p.label}<small>{p.help}</small>
          <textarea rows={9} spellCheck={false} wrap="off" value={draft[p.key]}
            onChange={(e) => setDraft({ ...draft, [p.key]: e.target.value })} />
          <input type="file" accept=".csv,.yaml,.yml,.txt" aria-label={`Open a file for ${p.label}`}
            onChange={(e) => { pick(p.key, e.target.files?.[0]); e.target.value = ""; }} />
        </label>))}
      {problem && <p className="error" role="alert">{problem}</p>}
      <button disabled={busy} onClick={async () => { setBusy(true); setProblem(await use(draft)); setBusy(false); }}>
        {busy ? "Auditing..." : "Run the audit"}</button>
      <details><summary>Events the log may hold</summary>
        <div className="scroll"><table>
          <thead><tr><th>by</th><th>event</th><th>detail</th></tr></thead>
          <tbody>{sample.vocabulary.map((v) => (
            <tr key={v.by + v.event}><td>{v.by}</td><td>{v.event}</td><td>{v.details.join(", ") || "free text"}</td></tr>))}</tbody>
        </table></div>
      </details>
    </section>
  );
}
