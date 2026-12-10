"use client";

import { useState } from "react";
import type { Draft } from "@/lib/reader";
import { price, type Row } from "@/lib/reconcile";
import { money, signed } from "./format";

type Props = {
  samples: { label: string; note: string }[];
  rows: Row[];
  onLog: (draft: { code: string; quantity: number; note: string; readBy: string }) => Promise<boolean>;
};

export function NoteReader({ samples, rows, onLog }: Props) {
  const [note, setNote] = useState(samples[0]?.note ?? "");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function edit(text: string) {
    setNote(text);
    setDraft(null);
    setError("");
  }

  async function read() {
    setBusy(true);
    setError("");
    setDraft(null);
    const res = await fetch("/api/read", { method: "POST", body: JSON.stringify({ note }) }).catch(() => null);
    const data = await res?.json().catch(() => null);
    if (res?.ok && data) setDraft(data);
    else setError(data?.error ?? "The server did not answer. Try again.");
    setBusy(false);
  }

  const line = draft?.ok ? rows.find((r) => r.code === draft.code) : undefined;

  return (
    <section>
      <h2>1. Read a note from the field</h2>
      <div className="chips">
        {samples.map((s) => (
          <button key={s.label} className={note === s.note ? "chip on" : "chip"} onClick={() => edit(s.note)}>
            {s.label}
          </button>
        ))}
      </div>
      <textarea aria-label="Field note" value={note} maxLength={500} rows={3} onChange={(e) => edit(e.target.value)} />
      <button className="primary" disabled={busy || !note.trim()} onClick={read}>
        {busy ? "Reading…" : "Read note"}
      </button>
      {error && <p className="refused">{error}</p>}
      {draft && !draft.ok && (
        <div className="draft refused" data-testid="refused">
          <strong>Not priced.</strong> {draft.reason}
          <small>Read by {draft.readBy}</small>
        </div>
      )}
      {draft?.ok && line && (
        <div className="draft" data-testid="draft">
          <strong>
            {line.description}: {signed(draft.quantity)} {line.unit} = {money(price(draft.quantity, line.unitCents))}
          </strong>
          <small>
            Priced at the bid rate, {line.code}. Read by {draft.readBy}.
          </small>
          <button
            className="primary"
            onClick={async () => {
              if (await onLog({ code: draft.code, quantity: draft.quantity, note, readBy: draft.readBy })) setDraft(null);
            }}
          >
            Log as change order
          </button>
        </div>
      )}
    </section>
  );
}
