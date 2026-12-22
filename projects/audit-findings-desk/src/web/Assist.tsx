import { useState } from "react";
import { call, type Assisted, type Detail, type Draft } from "./api.js";

const SAMPLE = `Vault.sol withdraw() sends ETH with an external call before updating the balance, so a receiver contract can call withdraw() again and drain the vault.
Reproduced on a fork with test key 0x4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318.`;

export function Assist({ user, engagement, saved }: { user: number; engagement: number; saved: (id: number) => void }) {
  const [notes, setNotes] = useState("");
  const [result, setResult] = useState<Assisted>();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [internal, setInternal] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = () => {
    setBusy(true);
    setError("");
    call<Assisted>(user, `/api/engagements/${engagement}/assist`, { notes })
      .then((r) => { setResult(r); setDraft(r.draft); }, (e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  };
  const save = () =>
    call<Detail>(user, `/api/engagements/${engagement}/findings`, { ...draft, internal_notes: internal })
      .then((f) => { setResult(undefined); setDraft(null); setNotes(""); setInternal(""); saved(f.id); }, (e: Error) => setError(e.message));

  const set = (k: keyof Draft, v: string) => setDraft((d) => d && { ...d, [k]: v });
  const text = (k: "title" | "contract" | "function_name", label: string) => (
    <label>{label}<input value={draft![k]} onChange={(e) => set(k, e.target.value)} /></label>
  );
  const area = (k: "description" | "recommendation", label: string) => (
    <label>{label}<textarea rows={4} value={draft![k]} onChange={(e) => set(k, e.target.value)} /></label>
  );
  const pick = (k: "impact" | "likelihood", label: string, values: string[]) => (
    <label>{label}<select value={draft![k]} onChange={(e) => set(k, e.target.value)}>{values.map((v) => <option key={v}>{v}</option>)}</select></label>
  );

  return (
    <aside>
      <h2>New finding from notes</h2>
      <label>Raw researcher notes
        <textarea rows={5} value={notes} maxLength={4000} onChange={(e) => setNotes(e.target.value)} placeholder="Name the contract file and the function, then what you saw." />
      </label>
      <div className="row">
        <button onClick={() => setNotes(SAMPLE)}>Load sample notes</button>
        <button className="primary" onClick={run} disabled={busy || notes.trim().length < 20}>{busy ? "Drafting" : "Draft finding"}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {result && (
        <>
          <ol className="steps">{result.steps.map((s) => <li key={s.name}><strong>{s.name}</strong> {s.detail}</li>)}</ol>
          <h3>What was passed on</h3>
          <pre>{result.notes}</pre>
          {result.similar.length > 0 && (
            <>
              <h3>Similar past findings</h3>
              <ul>{result.similar.map((p) => <li key={p.id}>{p.title} <small>{p.client}{p.same_client ? "" : " (reference only, not sent to the model)"}</small></li>)}</ul>
            </>
          )}
        </>
      )}
      {draft && (
        <div className="draft">
          <h3>Draft to check and edit</h3>
          {text("title", "Title")}
          <div className="row">
            {text("contract", "Contract")}
            {text("function_name", "Function")}
            {pick("impact", "Impact", ["low", "medium", "high", "critical"])}
            {pick("likelihood", "Likelihood", ["low", "medium", "high"])}
          </div>
          {area("description", "Description")}
          {area("recommendation", "Recommendation")}
          <label>Internal notes (never sent to the client)<input value={internal} onChange={(e) => setInternal(e.target.value)} /></label>
          <button className="primary" onClick={save}>Save as draft</button>
        </div>
      )}
    </aside>
  );
}
