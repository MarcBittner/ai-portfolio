import { useEffect, useState } from "react";

/** A date field that waits for a whole year, so that a typed 2027 is not read as the years 2, 20 and 202 on the way. */
export function Day({ value, onSave, step }: { value: string; onSave: (d: string) => void; step?: number }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return <input type="date" step={step} max="2100-12-31" value={text} onBlur={() => !text && setText(value)} onChange={(e) => {
    const d = e.target.value;
    setText(d);
    if (d >= "2000" && d !== value) onSave(d);
  }} />;
}
