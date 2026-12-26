import { useState } from "react";
import type { Answer, Step, Value } from "./types";
import { compare, show, words } from "./view";

const STATE: Record<Step["state"], string> = {
  waiting: "Not sent", sent: "Sent, no answer heard", unknown: "Uncertain", done: "Confirmed", refused: "Refused",
};

export function Run({ data, busy, act }: { data: Answer; busy: boolean; act: (a: string, args?: Record<string, Value>) => Promise<boolean> }) {
  const { view: v, case: c } = data;
  const [name, setName] = useState("");
  const s = c.systems;
  const silent = v.steps.find((x) => x.state === "unknown" || x.state === "sent");
  return (
    <section>
      <h2>{v.stage === "approve" ? "Approve these exact values" : "The four writes"}</h2>
      {v.stage === "approve" && <p className="soft">The approval holds for these values only. If one changes, it ends.</p>}
      {v.stage === "run" && <div className="card">
        <p>Approved by <b>{c.approver}</b>.</p>
        <label>What should go wrong?<select value={c.fault} disabled={busy} onChange={(e) => void act("fault", { fault: e.target.value })}>
          {Object.entries(v.faults).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
        <button className="go" disabled={busy} onClick={() => void act("run")}>Run the four writes</button></div>}
      {v.stage === "check" && <div className="card hotcard">
        <p>{silent?.id === "project" ? "The onboarding tool" : silent?.system} may already have saved this write, and sending it again could create a second record. The agent first asks for the key of the write.</p>
        <button className="go" disabled={busy} onClick={() => void act("run")}>Check and continue</button></div>}
      {v.stage === "done" && <div className="card good">
        <p><b>{compare(v) || "Nothing went wrong this time."}</b></p>
        <p className="soft">Reset the sample data to try another fault.</p></div>}
      {v.steps.map((x) => <Write key={x.id} step={x} open={v.stage === "approve"} />)}
      {v.stage === "approve" && <form className="card" onSubmit={(e) => { e.preventDefault(); if (name.trim()) void act("approve", { name: name.trim(), code: v.code }); }}>
        <label>Your name<input maxLength={60} value={name} onChange={(e) => setName(e.target.value)} placeholder="Any name will do" /></label>
        <button className="go" disabled={busy || !name.trim()}>Approve the four writes</button></form>}
      {c.ledger.length > 0 && <details open><summary>What is in each system now</summary>
        <div className="scroll"><table><tbody>
          <tr><th>CRM</th><td>1 deal, version {s.deal_version}, {show(s.deal.seats)} seats, stage "{show(s.deal.stage)}"</td></tr>
          <tr><th>Onboarding tool</th><td>{s.projects.length} {s.projects.length === 1 ? "project" : "projects"}{s.projects.map((p) => <small key={String(p.key)}>{show(p.name)}, key {show(p.key)}</small>)}</td></tr>
          <tr><th>Billing</th><td>{s.subscriptions.length} {s.subscriptions.length === 1 ? "subscription" : "subscriptions"}{s.subscriptions.map((p) => <small key={String(p.key)}>{show(p.seats)} seats, ${show(p.annual_value)} a year, key {show(p.key)}</small>)}</td></tr>
          <tr><th>Mailbox</th><td>{s.drafts.length} {s.drafts.length === 1 ? "draft" : "drafts"}, nothing sent</td></tr>
        </tbody></table></div></details>}
    </section>
  );
}

function Write({ step, open }: { step: Step; open: boolean }) {
  return (
    <details className={`card write ${step.state}`} open={open || step.state === "unknown" || step.state === "sent" || step.note.startsWith("Asked")}>
      <summary><span><b>{step.title}</b> <span className="soft">{step.system}</span></span><em>{STATE[step.state]}</em></summary>
      <dl>{Object.entries(step.payload).map(([k, x]) => <div key={k}><dt>{words(k)}</dt><dd>{show(x)}</dd></div>)}
        {step.key && <div><dt>key</dt><dd>{step.key}</dd></div>}</dl>
      {step.note && <p>{step.note}{step.tries > 1 && ` Sent ${step.tries} times.`}</p>}
    </details>
  );
}
