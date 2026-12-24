import { useState } from "react";

/** Keeps what is typed on screen, passes on only what can be used, and says so when the two differ. */
export function Field({ label, type, value, hint, valid, onValue }: {
  label: string; type: "date" | "number"; value: string; hint: string;
  valid: (text: string) => boolean; onValue: (text: string) => void;
}) {
  const [text, setText] = useState(value);
  const ok = valid(text);
  return (
    <label>
      {label}
      <input type={type} value={text} aria-invalid={!ok} {...(type === "number" ? { min: 1, max: 730 } : {})}
        onChange={(e) => { setText(e.target.value); if (valid(e.target.value)) onValue(e.target.value); }} />
      {!ok && <span className="wrong" role="status">{hint} Still using {value}.</span>}
    </label>
  );
}
