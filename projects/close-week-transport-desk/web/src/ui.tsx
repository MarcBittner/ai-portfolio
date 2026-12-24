import { useEffect, useState } from "react";
import { nightOf } from "./logic";
import type { Calendar, Row } from "./types";

export function Badge({ row, calendar }: { row: Row; calendar: Calendar }) {
  const kind = row.window === 3 ? "wait" : row.needs.length ? "if" : "go";
  const sign = { wait: "✕", if: "?", go: "✓" }[kind];
  const text = row.window === 3 ? "After the close" : nightOf(calendar, row.window) + (kind === "if" ? `, if ${row.needs.join(" and ")}` : "");
  return <span className={`badge ${kind}`}><i aria-hidden>{sign}</i>{text}</span>;
}

/** Keeps what is typed and hands it over when the field is left or Enter is pressed. */
export function Field({ label, value, type = "text", min, max, onSave }: {
  label: string; value: string | number; type?: string; min?: number; max?: number; onSave: (v: string) => Promise<string | null>;
}) {
  const [text, setText] = useState(String(value));
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => { setText(String(value)); setProblem(null); }, [value]);
  const save = async () => {
    if (text === String(value)) { setProblem(null); return; }
    if (type === "number" && !/^\d+$/.test(text)) { setProblem("Type a whole number, 0 or more."); return; }
    setProblem(await onSave(text));
  };
  return (
    <label><span>{label}</span>
      <input type={type} value={text} min={min} max={max} maxLength={60} aria-invalid={!!problem} onChange={(e) => setText(e.target.value)}
        onBlur={save} onKeyDown={(e) => { if (e.key === "Enter") void save(); }} />
      {problem && <em role="alert">{problem}</em>}
    </label>
  );
}
