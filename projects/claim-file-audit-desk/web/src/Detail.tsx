import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { ClaimFile } from "./types";
import { timer } from "./view";

export function Detail({ id, onChange }: { id: number; onChange: () => void }) {
  const [file, setFile] = useState<ClaimFile>();
  const [kind, setKind] = useState("client call");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const top = useRef<HTMLElement>(null);

  useEffect(() => { call<ClaimFile>(`/api/claims/${id}`).then(setFile).catch((e) => setError(e.message)); }, [id]);
  const opened = file !== undefined;
  useEffect(() => { if (opened) top.current?.scrollIntoView({ behavior: "smooth" }); }, [opened]);
  if (!file) return <section><p>{error || "Opening file..."}</p></section>;

  const act = (path: string, body: unknown = {}) =>
    call<ClaimFile>(`/api/claims/${id}${path}`, body)
      .then((f) => { setFile(f); setError(""); onChange(); })
      .catch((e) => setError(e.message));
  const stage = file.stages[file.stage - 1];

  return (
    <section className="detail" ref={top}>
      <h2>{file.insured} <small>{file.ref}, {file.peril}</small></h2>
      <ol className="flow">
        {file.stages.map((s) => (
          <li key={s.position} className={s.position < file.stage ? "done" : s.position === file.stage ? "now" : ""}>
            {s.name}<small>{s.owner_role}{s.sla_days ? `, ${s.sla_days} days` : ""}</small>
          </li>
        ))}
      </ol>
      {error && <p role="alert">{error}</p>}
      {stage.exit_item && (
        <div className="row">
          <span>{stage.name}: <b className={file.overdue ? "bad" : ""}>{timer(file)}</b>. Needs: {stage.exit_item} ({file.items.includes(stage.exit_item) ? "on file" : "missing"}).</span>
          <button disabled={file.items.includes(stage.exit_item)} onClick={() => act(`/items/${stage.position}`)}>Add {stage.exit_item}</button>
          <button className="primary" onClick={() => act("/advance")}>Hand off to next stage</button>
        </div>
      )}
      <h3>File audit</h3>
      <ul className="checks">
        {file.checks.map((c) => {
          const raised = file.findings.find((f) => f.check_key === c.check_key);
          return (
            <li key={c.check_key}>
              <span className={c.passed ? "good" : "bad"}>{c.passed ? "Pass" : "Fail"}</span> {c.label} <small>{c.evidence}</small>
              {raised && <em> Raised as {raised.outcome}.</em>}
              {!c.passed && !raised && (
                <span className="row">
                  <button onClick={() => act("/findings", { check_key: c.check_key, outcome: "system fix" })}>Send to backlog</button>
                  <button onClick={() => act("/findings", { check_key: c.check_key, outcome: "coaching item" })}>Coaching item</button>
                </span>
              )}
            </li>
          );
        })}
      </ul>
      <h3>Calls and emails</h3>
      <form className="row" onSubmit={(e) => { e.preventDefault(); act("/contact", { kind, note }).then(() => setNote("")); }}>
        <select aria-label="Contact type" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option>client call</option><option>client email</option><option>carrier email</option>
        </select>
        <input aria-label="What was said" placeholder="What was said" value={note} minLength={3} maxLength={200} required onChange={(e) => setNote(e.target.value)} />
        <button>Log contact</button>
      </form>
      <ul>{file.log.map((l, i) => <li key={i}><small>{l.at}</small> {l.kind}: {l.note}</li>)}</ul>
    </section>
  );
}
