import { useState } from "react";
import { call } from "./api";
import type { Change, Rules } from "./types";

const FIELDS: [keyof Rules, string][] = [
  ["payoff_buffer_days", "Days a payoff letter must outlast funding"],
  ["insurance_days", "Days insurance must outlast funding"],
  ["max_cltv", "Highest combined loan-to-value (%)"],
];

export default function RuleChange({ rules, busy, onApply }: { rules: Rules; busy: boolean; onApply: (r: Rules) => void }) {
  const [draft, setDraft] = useState(rules);
  const [preview, setPreview] = useState<{ changes: Change[]; files_checked: number } | null>(null);
  const [error, setError] = useState("");

  async function check() {
    setError("");
    try {
      setPreview(await call("/api/rules/preview", draft));
    } catch (e) {
      setPreview(null);
      setError(`${(e as Error).message}. Check that each rule is in range.`);
    }
  }

  return (
    <section>
      <h2>Change a rule: see who it hits first</h2>
      <div className="row">
        {FIELDS.map(([key, label]) => (
          <label key={key}>{label}
            <input type="number" value={draft[key]} onChange={(e) => { setDraft({ ...draft, [key]: Number(e.target.value) }); setPreview(null); }} />
          </label>
        ))}
      </div>
      <div className="row">
        <button onClick={check}>Preview impact</button>
        <button disabled={busy || !preview} onClick={() => onApply(draft)}>Apply rules</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {preview && (
        <div role="status">
          <p><b>{preview.changes.length} of {preview.files_checked} files would change stage.</b> Nothing has been changed yet.</p>
          <ul>
            {preview.changes.map((c) => (
              <li key={c.file_id}><b>{c.file_id}</b> {c.homeowner}: {c.before} → {c.after}{c.why.length > 0 && ` (${c.why.join("; ")})`}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
