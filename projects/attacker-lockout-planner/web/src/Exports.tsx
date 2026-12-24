import { useEffect, useState } from "react";
import type { Docs } from "./types";

const PARTS: { id: keyof Docs; label: string; about: string }[] = [
  { id: "iam", label: "IAM export", about: "Output of aws iam get-account-authorization-details, plus a list AccessKeys with the rows of aws iam list-access-keys." },
  { id: "trail", label: "CloudTrail records", about: "A CloudTrail log file with its Records list. Only calls made with the leaked key, and with what it opened, are followed." },
  { id: "estate", label: "Estate", about: "What no export knows: the leaked key, the time, the accounts you recognise, what each secret opens, hosts, and which service needs what." },
];

export function Exports({ documents, busy, error, onUse }: { documents: Docs; busy: boolean; error: string; onUse: (d: Docs) => void }) {
  const [draft, setDraft] = useState(documents);
  const [tab, setTab] = useState<keyof Docs>("iam");
  useEffect(() => setDraft(documents), [documents]);
  const part = PARTS.find((p) => p.id === tab)!;
  return (
    <section>
      <h2>The exports behind it, or your own</h2>
      <p>Edit or paste, then check. Take real names and keys out first. The server reads the text for each check and keeps no copy.</p>
      <div className="row" role="group" aria-label="Export">{PARTS.map((p) => <button key={p.id} aria-pressed={tab === p.id} onClick={() => setTab(p.id)}>{p.label}</button>)}</div>
      <p><small>{part.about}</small></p>
      <textarea aria-label={part.label} rows={14} wrap="off" spellCheck={false} value={draft[tab]} onChange={(e) => setDraft({ ...draft, [tab]: e.target.value })} />
      <div className="row"><button className="primary" disabled={busy} onClick={() => onUse(draft)}>Use these exports</button>
        <button onClick={() => setDraft(documents)}>Undo my edits</button><small>Starts with an empty plan.</small></div>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
