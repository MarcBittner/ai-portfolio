import { useEffect, useState } from "react";

/** A number field that keeps what is typed and hands it on when the field is left or Enter is pressed. */
export function Num({ value, onSave, label, blank = false }:
  { value: number | null | undefined; onSave: (n: number | null) => void; label: string; blank?: boolean }) {
  const shown = value === null || value === undefined ? "" : String(value);
  const [text, setText] = useState(shown);
  useEffect(() => setText(shown), [shown]);
  const clean = text.replace(/[,\s]/g, "");
  const bad = clean === "" ? !blank : !/^-?\d*\.?\d+$/.test(clean);
  const save = () => {
    if (!bad && clean !== shown) onSave(clean === "" ? null : Number(clean));
  };
  return (
    <input className={bad ? "num bad" : "num"} inputMode="decimal" aria-label={label} title={bad ? "Type a number" : label}
      aria-invalid={bad} maxLength={12} value={text} onChange={(e) => setText(e.target.value)}
      onBlur={() => (bad ? setText(shown) : save())} onKeyDown={(e) => e.key === "Enter" && save()} />
  );
}
