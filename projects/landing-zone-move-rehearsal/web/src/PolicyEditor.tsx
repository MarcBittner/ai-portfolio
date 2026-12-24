import { useState } from "react";
import type { Update } from "./App";
import { type AccountResult, type Org, type Workspace, validatePolicy } from "./rehearse";

export function PolicyEditor({ id, w, org, accounts, update, close }: { id: string; w: Workspace; org: Org; accounts: AccountResult[]; update: Update; close: () => void }) {
  const policy = org.policies.find((p) => p.id === id)!;
  const live = JSON.stringify(policy.doc, null, 2);
  const [text, setText] = useState(live);
  const [seen, setSeen] = useState(live);
  const [note, setNote] = useState<{ bad: boolean; text: string } | null>(null);
  // An exception drafted elsewhere changes the document: show it, unless the reader has typed something.
  if (live !== seen) { setSeen(live); if (text === seen) setText(live); }
  const at = org.nodes.filter((n) => n.policies.includes(id));
  const under = accounts.filter((a) => a.levelsAfter.some((l) => l.policies.some((p) => p.id === id)));

  const apply = () => {
    try {
      const doc = validatePolicy(text);
      update((x) => ({ ...x, edits: { ...x.edits, [id]: doc }, exceptions: x.exceptions.filter((e) => e.policyId !== id) }));
      setText(JSON.stringify(doc, null, 2));
      setNote({ bad: false, text: "Applied to the rehearsal. The verdicts above are recalculated." });
    } catch (e) { setNote({ bad: true, text: (e as Error).message }); }
  };
  const restore = () => {
    const original = JSON.stringify(w.org.policies.find((p) => p.id === id)!.doc, null, 2);
    update((x) => { const edits = { ...x.edits }; delete edits[id]; return { ...x, edits, exceptions: x.exceptions.filter((e) => e.policyId !== id) }; });
    setText(original);
    setNote({ bad: false, text: "Back to the policy as it is today." });
  };
  return (
    <section id="policy" className="panel">
      <h2>{policy.name}</h2>
      <p className="note">{id}. Attached at {at.map((n) => n.name).slice(0, 6).join(", ")}{at.length > 6 ? ` and ${at.length - 6} more` : ""}. In the target layout {under.length} account{under.length === 1 ? "" : "s"} inherit{under.length === 1 ? "s" : ""} it.</p>
      <textarea aria-label={`Policy ${policy.name}`} spellCheck={false} rows={18} value={text} readOnly={policy.awsManaged} onChange={(e) => setText(e.target.value)} />
      <div className="inline">
        {policy.awsManaged ? <span>AWS manages this policy. It cannot be edited.</span> : <><button onClick={apply} disabled={text === live}>Check and apply</button><button className="quiet" onClick={restore}>Back to today's policy</button></>}
        <button className="quiet" onClick={close}>Close</button>
      </div>
      {w.exceptions.some((e) => e.policyId === id) && <p className="note">Applying your text makes the drafted exceptions in this policy part of it.</p>}
      {note && <p role={note.bad ? "alert" : "status"}>{note.text}</p>}
    </section>
  );
}
