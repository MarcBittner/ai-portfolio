import { useEffect, useState } from "react";

type Props = { label: string; value: number | null; min: number; max: number; empty?: boolean; bare?: boolean; onChange: (v: number | null) => void };

/** Takes a number when the field is left or Enter is pressed, and says what is wrong with one it cannot take. */
export function NumberField({ label, value, min, max, empty, bare, onChange }: Props) {
  const [text, setText] = useState(value === null ? "" : String(value));
  const [fault, setFault] = useState("");
  useEffect(() => {
    setText(value === null ? "" : String(value));
    setFault("");
  }, [value]);
  const take = () => {
    const raw = text.replace(/[,\s$]/g, "");
    if (raw === "" && empty) return void (value !== null && onChange(null));
    const v = Number(raw);
    if (raw === "" || !Number.isFinite(v) || v < min || v > max) {
      return setFault(`A number from ${min.toLocaleString("en-US")} to ${max.toLocaleString("en-US")}`);
    }
    setFault("");
    if (v !== value) onChange(v);
  };
  return (
    <label className={bare ? "number bare" : "number"}>
      <span className={bare ? "sr" : ""}>{label}</span>
      <input inputMode="decimal" value={text} maxLength={14} aria-invalid={!!fault} onChange={(e) => setText(e.target.value)}
        onBlur={take} onKeyDown={(e) => e.key === "Enter" && take()} placeholder={empty ? "no limit" : ""} />
      {fault && <em role="alert">{fault}</em>}
    </label>
  );
}
