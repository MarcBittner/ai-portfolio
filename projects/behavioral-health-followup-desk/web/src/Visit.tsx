import { useState } from "react";
import { api } from "./api";
import type { Note, Run, State } from "./types";
import { usd } from "./view";

export function Visit({ note, run, vendor, reload }: { note: Note; run?: Run; vendor: State["vendors"][number]; reload: () => unknown }) {
  const [body, setBody] = useState(note.body);
  const [text, setText] = useState<string>();
  const [who, setWho] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const message = text ?? run?.finalText ?? run?.draft ?? "";

  const act = async (label: string, path: string, payload: unknown) => {
    setBusy(label);
    setError("");
    try {
      await api(path, "POST", payload);
      if (label !== "approve") setText(undefined);
    } catch (e) {
      setError((e as Error).message);
    }
    await reload();
    setBusy("");
  };
  const path = `/api/notes/${note.id}`;

  return (
    <article>
      <h2>{note.title}: {note.patient.name}</h2>
      <label>Visit note (you can edit it)
        <textarea rows={5} value={body} onChange={(e) => setBody(e.target.value)} />
      </label>
      <p className="muted">Next visit booked: {note.nextVisit}</p>
      <div className="row">
        <button disabled={!!busy} onClick={() => act("model", `${path}/run`, { body, useModel: true })}>
          {busy === "model" ? "Drafting (up to 25 s)..." : "Draft with AI"}
        </button>
        <button className="quiet" disabled={!!busy} onClick={() => act("template", `${path}/run`, { body, useModel: false })}>Draft without a model</button>
        <button className="quiet" disabled={!!busy} onClick={() => act("raw", `${path}/run`, { sendRaw: true })}>Try sending the raw note</button>
      </div>
      <p className="muted">{vendor.name}: {vendor.baa ? "business associate agreement on file" : "no business associate agreement"}, so it gets {vendor.gets}.</p>
      {error && <p className="error">{error}</p>}

      {run && (
        <>
          <ol className="steps">
            {run.steps.map((s) => <li key={s.name} className={s.state}><strong>{s.name}</strong> {s.detail}</li>)}
          </ol>

          {run.sent && (
            <details open>
              <summary>What the model would see</summary>
              <pre>{run.sent}</pre>
              <div className="scroll">
                <table>
                  <thead><tr><th>Placeholder</th><th>Stays inside our system</th></tr></thead>
                  <tbody>{run.replaced.map((r) => <tr key={r.token}><td><code>{r.token}</code></td><td>{r.value}</td></tr>)}</tbody>
                </table>
              </div>
            </details>
          )}

          {run.status === "escalated" ? (
            <p className="alert">No message was drafted. A clinician has to call this patient.</p>
          ) : (
            <section className="message">
              <h3>Follow-up text to the patient</h3>
              <p className="muted">Written by: {run.source}. Model cost of this run: {usd(run.costUsd)}.</p>
              <textarea aria-label="Message to patient" rows={4} value={message} disabled={run.status === "approved"} onChange={(e) => setText(e.target.value)} />
              {run.rejectedDraft && <p className="rejected"><strong>Rejected model draft:</strong> {run.rejectedDraft}</p>}
              <ul className="checks">{run.checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "stop"}>{c.ok ? "Pass" : "Fail"}: {c.name}</li>)}</ul>
              {run.status === "approved" ? (
                <p className="done">Approved by {run.approvedBy}. Queued in a simulated outbox; nothing is really sent.</p>
              ) : (
                <div className="row">
                  <input aria-label="Your name" placeholder="Your name" value={who} onChange={(e) => setWho(e.target.value)} />
                  <button disabled={!!busy} onClick={() => act("approve", `${path}/approve`, { reviewer: who, text: message })}>Approve message</button>
                </div>
              )}
            </section>
          )}

          <h3>Tasks for the care team</h3>
          <ul>{run.tasks.map((t) => <li key={t}>{t}</li>)}</ul>
        </>
      )}
    </article>
  );
}
