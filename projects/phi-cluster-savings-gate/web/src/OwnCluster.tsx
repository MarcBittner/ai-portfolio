import { useState, type Dispatch, type SetStateAction } from "react";
import { stringify } from "yaml";
import { parseProposals } from "./engine/input";
import { messageOf } from "./engine/quantity";
import { prepare, proposeFromUsage, type Inputs } from "./engine/plan";

const FILES = [
  { key: "cluster", title: "Cluster file", hint: "kubectl get nodes,deploy,sts,ds,hpa,pdb,pc,ns -A -o yaml", rows: 14 },
  { key: "usage", title: "Usage file", hint: "busy_cpu: cores the whole workload uses in its busy hour. peak_memory: the highest of one pod, without the mesh sidecar.", rows: 8 },
  { key: "prices", title: "Price file", hint: "Dollars an hour per instance type. Leave spot empty if you do not use it.", rows: 5 },
  { key: "proposals", title: "Changes to check", hint: "Up to 10. Each has an id, a title, the saving claimed a month, the engineer-days and its patches.", rows: 10 },
] as const;

export function OwnCluster({ draft, setDraft, onUse, onClose }: { draft: Inputs; setDraft: Dispatch<SetStateAction<Inputs>>; onUse: (i: Inputs) => void; onClose: () => void }) {
  const [message, setMessage] = useState<{ bad: boolean; text: string } | null>(null);
  const set = (patch: Partial<Inputs>) => setDraft((d) => ({ ...d, ...patch }));
  const attempt = (f: () => void) => {
    setMessage(null);
    try { f(); } catch (e) { setMessage({ bad: true, text: messageOf(e) }); }
  };
  const number = (label: string, value: number, change: (n: number) => void) => (
    <label>{label}<input type="number" min="0" step="any" value={Number.isNaN(value) ? "" : value} onChange={(e) => change(e.target.valueAsNumber)} /></label>
  );

  return (
    <section className="card own">
      <h2>Use your own cluster</h2>
      <p>Paste or open your files. They are read in this tab and are never sent anywhere.</p>
      <div className="row">
        {number("Hourly commitment ($)", draft.commitment, (n) => set({ commitment: n }))}
        {number("Commitment discount (%)", Number((draft.discount * 100).toFixed(2)), (n) => set({ discount: n / 100 }))}
        <label>Label of critical workloads<input value={draft.criticalLabel} onChange={(e) => set({ criticalLabel: e.target.value })} /></label>
        <label>Label of PHI workloads and nodes<input value={draft.phiLabel} onChange={(e) => set({ phiLabel: e.target.value })} /></label>
      </div>
      {FILES.map((f) => (
        <div key={f.key} className="file">
          <div className="row between">
            <label htmlFor={f.key}>{f.title}</label>
            <input type="file" aria-label={`Open ${f.title}`} accept=".yaml,.yml,.csv,.json,.txt" onChange={async (e) => {
              const file = e.target.files?.[0];
              if (file) set({ [f.key]: await file.text() });
            }} />
          </div>
          <p className="note">{f.hint}</p>
          <textarea id={f.key} spellCheck={false} rows={f.rows} value={draft[f.key]} onChange={(e) => set({ [f.key]: e.target.value })} />
        </div>
      ))}
      {message && <p className={message.bad ? "problem" : "repaired"} role="alert">{message.text}</p>}
      <div className="row">
        <button className="primary" onClick={() => attempt(() => { prepare(draft); parseProposals(draft.proposals); onUse(draft); })}>Check this cluster</button>
        <button onClick={() => attempt(() => {
          const drafts = proposeFromUsage(prepare(draft));
          if (!drafts.length) return setMessage({ bad: false, text: "No workload asks for much more CPU than it uses, so there is nothing to draft." });
          set({ proposals: stringify(drafts) });
          setMessage({ bad: false, text: `${drafts.length} ${drafts.length === 1 ? "change" : "changes"} drafted from the usage file. Press Check this cluster to test them.` });
        })}>Draft changes from usage</button>
        <button onClick={onClose}>Back</button>
      </div>
    </section>
  );
}
