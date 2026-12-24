import { useEffect, useState } from "react";
import { readDay } from "./rehearse";

/** Keeps a half-typed date in the field and passes on only a real one. */
export function DayInput({ value, set, min, max }: { value: string; set: (day: string) => void; min?: string; max?: string }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return <input type="date" value={text} min={min} max={max} onBlur={() => setText(value)} onChange={(e) => { setText(e.target.value); const day = readDay(e.target.value); if (day) set(day); }} />;
}
