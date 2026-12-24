import { useEffect, useId, useState } from "react";

export function NumberField({ label, unit, value, min, max, onSet, wide }: {
  label: string; unit?: string; value: number; min: number; max: number; onSet: (n: number) => void; wide?: boolean;
}) {
  const id = useId();
  const [draft, setDraft] = useState(String(value));
  useEffect(() => setDraft(String(value)), [value]);
  const n = Number(draft);
  const ok = draft.trim() !== "" && n >= min && n <= max;
  const commit = () => { if (ok && n !== value) onSet(n); };
  return (
    <div className={wide ? "field wide" : "field"}>
      <label htmlFor={id}>{label}</label>
      <span className="with-unit">
        <input id={id} inputMode="decimal" value={draft} aria-invalid={!ok} onChange={(e) => setDraft(e.target.value)} onBlur={commit}
          onKeyDown={(e) => e.key === "Enter" && commit()} />
        {unit && <span>{unit}</span>}
      </span>
      {!ok && <span className="bad" role="alert">Enter a number from {min} to {max}. Still using {value}.</span>}
    </div>
  );
}

export function download(name: string, text: string, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "store";
