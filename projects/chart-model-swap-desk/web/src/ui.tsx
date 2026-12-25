import { useEffect, useState } from "react";
import { head } from "./logic";
import type { Desk, Look, Review } from "./types";

export type Commit = (edit: (now: Desk) => Desk | Promise<Desk>, what: string, showOn?: string) => Promise<string | null>;
/** The second click of a double click would answer the next chart unseen, or take an undo back. */
export const once = (act: () => void) => (e: { detail: number }) => { if (e.detail < 2) act(); };
export interface PageProps { desk: Desk; review: Review; busy: boolean; commit: Commit; run: (...change: Parameters<Commit>) => Promise<void> }

export function Badge({ look }: { look: Look }) {
  const kind = look.verdict ?? "none";
  return <span className={`badge ${kind}`}><i aria-hidden>{{ switch: "✓", keep: "✕", open: "?", none: "…" }[kind]}</i>{head(look)}</span>;
}

/** Keeps what is typed and hands it over when the field is left or Enter is pressed. */
export function NumberField({ label, value, onSave }: { label: string; value: number; onSave: (v: number) => Promise<string | null> }) {
  const [text, setText] = useState(String(value));
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => { setText(String(value)); setProblem(null); }, [value]);
  const save = async () => {
    if (text === String(value)) { setProblem(null); return; }
    if (!/^\d+(\.\d+)?$/.test(text.trim())) { setProblem("Type a number, 0 or more."); return; }
    setProblem(await onSave(Number(text)));
  };
  return (
    <label><span>{label}</span>
      <input inputMode="decimal" value={text} maxLength={12} aria-invalid={!!problem} onChange={(e) => setText(e.target.value)}
        onBlur={save} onKeyDown={(e) => { if (e.key === "Enter") void save(); }} />
      {problem && <em role="alert">{problem}</em>}
    </label>
  );
}

export function Copy({ text, label }: { text: string; label: string }) {
  const [said, setSaid] = useState("");
  return (
    <div className="buttons"><button className="primary" onClick={async () => {
      try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser refused. Select the text and copy it."); }
    }}>{label}</button><span role="status">{said}</span></div>
  );
}
