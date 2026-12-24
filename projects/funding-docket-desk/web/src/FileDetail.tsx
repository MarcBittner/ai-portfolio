import { useState } from "react";
import type { DocketFile } from "./types";
import { dollars, shortDate, STATUS_TEXT } from "./view";

interface Props {
  file: DocketFile; busy: boolean;
  onAccept: (documentId: number, note: string) => void;
  onReject: (documentId: number) => void;
}

export default function FileDetail({ file, busy, onAccept, onReject }: Props) {
  const [notes, setNotes] = useState<Record<number, string>>({});
  return (
    <section aria-label={`File ${file.id}`}>
      <h2>{file.id}: {file.homeowner}</h2>
      <p>{file.address}, {file.city}. Home value {dollars(file.home_value)}, mortgage balance {dollars(file.balance)}, funding {dollars(file.investment)} on {shortDate(file.funding_date)}.</p>
      {file.conditions.map((c) => (
        <article key={c.kind}>
          <h3>{c.label} <span className={`tag ${c.status}`}>{STATUS_TEXT[c.status]}</span></h3>
          {c.document && (
            <>
              <ul className="checks">
                {c.checks.map((x) => <li key={x.label} className={x.ok ? "ok" : "bad"}>{x.ok ? "✓" : "✗"} <b>{x.label}.</b> {x.detail}</li>)}
              </ul>
              <p className="muted">{c.document.read_by}</p>
              {c.document.accepted_note && <p className="muted">Reviewer note: {c.document.accepted_note}</p>}
              <details><summary>Document text</summary><pre>{c.document.body}</pre></details>
              {c.status === "review" && (
                <div className="row">
                  <input aria-label={`Reason to accept ${c.label}`} placeholder="Reason to accept" maxLength={200}
                    value={notes[c.document.id] ?? ""} onChange={(e) => setNotes({ ...notes, [c.document!.id]: e.target.value })} />
                  <button disabled={busy || (notes[c.document.id] ?? "").trim().length < 3} onClick={() => onAccept(c.document!.id, notes[c.document!.id])}>Accept</button>
                  <button disabled={busy} onClick={() => onReject(c.document!.id)}>Ask for a new copy</button>
                </div>
              )}
            </>
          )}
        </article>
      ))}
    </section>
  );
}
