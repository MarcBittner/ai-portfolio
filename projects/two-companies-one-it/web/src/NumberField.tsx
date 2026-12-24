import { useEffect, useState } from "react";

type Props = { label: string; value: number; max: number; set: (n: number) => Promise<boolean> };

/** Applies on Enter or when the reader leaves the field, so half-typed numbers never reach the plan. */
export function NumberField({ label, value, max, set }: Props) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const apply = async () => {
    const n = Number(text);
    if (text.trim() === "" || !Number.isInteger(n) || n < 0 || n > max) return setText(String(value));
    if (n !== value && !(await set(n))) setText(String(value));
  };
  return (
    <label>
      {label}
      <input inputMode="numeric" value={text} onChange={(e) => setText(e.target.value)} onBlur={apply}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
    </label>
  );
}
