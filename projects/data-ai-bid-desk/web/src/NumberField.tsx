import { useEffect, useState } from "react";
import type { Lang } from "./types";
import { num, WORDS } from "./words";

type Props = { label: string; value: number; min: number; max: number; lang: Lang; money?: boolean; onSave: (n: number) => void };

const read = (s: string, lang: Lang): number => {
  const tight = s.replace(/[\s\u00a0\u202f$]/g, "");
  return tight ? Number(lang === "fr" ? tight.replace(",", ".") : tight.replace(/,/g, "")) : NaN;
};

/** Saves on Enter or when left, so half-typed numbers are never sent. */
export function NumberField({ label, value, min, max, lang, money, onSave }: Props) {
  const [text, setText] = useState(num(value, lang));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(num(value, lang)); setBad(false); }, [value, lang]);
  const save = () => {
    const n = read(text, lang);
    if (!Number.isFinite(n) || n < min || n > max) { setBad(true); return; }
    setBad(false);
    if (n !== value) onSave(n); else setText(num(value, lang));
  };
  return (
    <label className="field"><span>{label}</span>
      <span className="unit">{money && lang === "en" && "$"}
        <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => setText(e.target.value)} onBlur={save}
          onKeyDown={(e) => e.key === "Enter" && save()} />{money && lang === "fr" && "$"}</span>
      {bad && <em role="alert">{WORDS[lang].between(num(min, lang), num(max, lang))}</em>}
    </label>
  );
}
