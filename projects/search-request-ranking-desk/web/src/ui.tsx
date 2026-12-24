import { useState } from "react";

export function Copy({ text, label }: { text: string; label: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied"); }
    catch { setSaid("The browser refused. Select the text and copy it by hand"); }
  };
  return <span className="copy"><button onClick={copy}>{label}</button> <span role="status" className="muted">{said}</span></span>;
}

/** Keeps what is typed until it is a valid number, so a half typed value never reaches the plan. */
export function NumberBox({ label, value, min = 0, max, step = 1, onChange }: { label: string; value: number; min?: number; max: number; step?: number; onChange: (n: number) => void }) {
  const [text, setText] = useState<string | null>(null);
  const ok = (t: string) => t.trim() !== "" && Number.isFinite(Number(t)) && Number(t) >= min && Number(t) <= max;
  return (
    <label className="num">{label}
      <input type="number" inputMode="decimal" min={min} max={max} step={step} value={text ?? value} aria-invalid={text !== null && !ok(text)}
        onChange={(e) => { setText(e.target.value); if (ok(e.target.value)) onChange(Number(e.target.value)); }} onBlur={() => setText(null)} />
      {text !== null && !ok(text) && <em className="error">{min} to {max}</em>}
    </label>
  );
}
