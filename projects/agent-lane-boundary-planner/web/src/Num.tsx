import { useEffect, useState } from "react";

/** A number field that can be emptied while typing. The last good number stays in force until a new one is there. */
export function Num({ value, max, onChange, ...rest }: { value: number; max: number; onChange: (n: number) => void; id?: string; className?: string; step?: number; "aria-label"?: string; "aria-describedby"?: string }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (t !== "" && Number(t) === value ? t : String(value))), [value]);
  return (
    <input {...rest} type="number" min={0} max={max} value={text} onBlur={() => setText(String(value))} onChange={(e) => {
      setText(e.target.value);
      if (e.target.value !== "") onChange(Math.min(max, Math.max(0, Number(e.target.value) || 0)));
    }} />
  );
}
