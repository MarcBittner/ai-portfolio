import { useMemo, useState } from "react";
import type { Update } from "./App";
import { buildPlan } from "./plan";
import { type Workspace, byId } from "./rehearse";

export function PlanView({ w, update }: { w: Workspace; update: Update }) {
  const [open, setOpen] = useState(false);
  const plan = useMemo(() => (open ? buildPlan(w) : null), [w, open]);
  const name = (id: string) => w.org.policies.find((p) => p.id === id)!.name;
  const download = () => {
    const url = URL.createObjectURL(new Blob([plan!.script], { type: "text/x-shellscript" }));
    Object.assign(document.createElement("a"), { href: url, download: "plan.sh" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="panel" id="plan">
      <div className="detail-top">
        <h2>Change plan</h2>
        <button onClick={() => setOpen(!open)}>{open ? "Close the plan" : "Write the change plan"}</button>
      </div>
      {(w.attachments.length > 0 || Object.keys(w.edits).length > 0) && (
        <ul className="plain">
          {w.attachments.map((t) => <li key={t.nodeId + t.policyId}>Drafted: attach {name(t.policyId)} to {byId(w.org, t.nodeId)!.name}. <button className="link" onClick={() => update((x) => ({ ...x, attachments: x.attachments.filter((o) => o !== t) }))}>Remove</button></li>)}
          {Object.keys(w.edits).map((id) => <li key={id}>Drafted: edit of {name(id)}. <button className="link" onClick={() => update((x) => { const edits = { ...x.edits }; delete edits[id]; return { ...x, edits }; })}>Remove</button></li>)}
        </ul>
      )}
      {!plan && <p className="note">Policy changes first, then the accounts that may move: those without an exception first, fewest logged calls first. The whole organization is replayed after every step.</p>}
      {plan && plan.refused.length > 0 && <div role="alert"><strong>No plan.</strong><ul className="plain">{plan.refused.map((r) => <li key={r}>{r}</li>)}</ul></div>}
      {plan && plan.refused.length === 0 && (
        <>
          <div className="scroll"><table className="cards">
            <thead><tr><th>Step</th><th>Change</th><th>Calls replayed</th><th>Newly blocked</th></tr></thead>
            <tbody>{plan.steps.map((s, i) => <tr key={s.title}><td>{i + 1}</td><td>{s.title}</td><td data-label="Calls replayed">{s.replayed.toLocaleString("en-US")}</td><td data-label="Newly blocked">{s.newlyBlocked}</td></tr>)}</tbody>
          </table></div>
          {plan.leftOut.length > 0 && <><h3>Not in this plan</h3><ul className="plain">{plan.leftOut.map((l) => <li key={l.name}><strong>{l.name}</strong>: {l.why}</li>)}</ul></>}
          <h3>plan.sh</h3>
          <pre>{plan.script}</pre>
          <button className="self" onClick={download}>Download plan.sh</button>
        </>
      )}
    </section>
  );
}
