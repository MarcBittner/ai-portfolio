import { useEffect, useId, useState, type ReactNode } from "react";

/** A number the reader types. The desk only takes it when it is in range; until then it keeps the last good one. */
export function NumberField({ label, value, min, max, unit, bare, onChange }: {
  label: string; value: number; min: number; max: number; unit?: string; bare?: boolean; onChange: (n: number) => void;
}) {
  const id = useId();
  const [text, setText] = useState(String(value));
  const parsed = Number(text.replace(/[$,\s]/g, ""));
  const ok = text.trim() !== "" && Number.isFinite(parsed) && parsed >= min && parsed <= max;
  useEffect(() => { setText((t) => (Number(t.replace(/[$,\s]/g, "")) === value && t.trim() !== "" ? t : String(value))); }, [value]);
  return (
    <span className={bare ? "field bare" : "field"}>
      <label htmlFor={id} className={bare ? "hidden" : undefined}>{label}{unit ? `, ${unit}` : ""}</label>
      <input id={id} inputMode="decimal" value={text} aria-invalid={!ok} maxLength={16}
        onChange={(e) => {
          setText(e.target.value);
          const n = Number(e.target.value.replace(/[$,\s]/g, ""));
          if (e.target.value.trim() !== "" && Number.isFinite(n) && n >= min && n <= max) onChange(n);
        }} />
      {!ok && <small className="error">Enter {min.toLocaleString("en-US")} to {max.toLocaleString("en-US")}. Still using {value.toLocaleString("en-US")}.</small>}
    </span>
  );
}

export function Check({ label, value, onChange }: { label: string; value: boolean; onChange: (v: boolean) => void }) {
  return <label className="check"><input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} /> <span>{label}</span></label>;
}

export function Pick<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: readonly (readonly [T, string])[]; onChange: (v: T) => void;
}) {
  return <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value as T)}>{options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select>;
}

export const Scroll = ({ children }: { children: ReactNode }) => <div className="scroll">{children}</div>;

export function CopyText({ text, name }: { text: string; name: string }) {
  const [said, setSaid] = useState("");
  useEffect(() => setSaid(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      setSaid("Your browser blocked copying. Select the text and copy it yourself.");
    }
  };
  return (
    <div>
      <textarea className="letter" readOnly value={text} rows={Math.min(26, text.split("\n").length + 4)} aria-label={name} />
      <button onClick={copy}>Copy {name.toLowerCase()}</button> <span role="status">{said}</span>
    </div>
  );
}
