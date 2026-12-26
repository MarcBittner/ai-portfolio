import { useState } from "react";

interface Props {
  label: string;
  value: number;
  low: number;
  high: number;
  onChange: (n: number) => void;
  hideLabel?: boolean;
}

/** Keeps what is typed until it is a number in range; says what is allowed otherwise. */
export function NumberField({ label, value, low, high, onChange, hideLabel }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  const n = Number((draft ?? "").trim() || NaN);
  const wrong = draft !== null && !(n >= low && n <= high);
  return (
    <label className="number">
      <span className={hideLabel ? "sr" : ""}>{label}</span>
      <input
        inputMode="decimal" value={draft ?? String(value)} aria-invalid={wrong}
        onChange={(e) => {
          const next = e.target.value.slice(0, 12);
          setDraft(next);
          const typed = Number(next.trim() || NaN);
          if (typed >= low && typed <= high) onChange(typed);
        }}
        onBlur={() => setDraft(null)}
      />
      {wrong && <small className="wrong" role="alert">{low.toLocaleString("en-US")} to {high.toLocaleString("en-US")}</small>}
    </label>
  );
}
