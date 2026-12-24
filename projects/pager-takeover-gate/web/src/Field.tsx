import { useEffect, useState } from "react";

/** Commits on blur or Enter, so half a number is never sent. */
export function NumberField({ value, onCommit, label, max, whole }: {
  value: number; onCommit: (v: number) => void; label: string; max: number; whole?: boolean;
}) {
  const [text, setText] = useState(String(value));
  const [wrong, setWrong] = useState(false);
  useEffect(() => setText(String(value)), [value]);
  const commit = () => {
    const v = whole ? Math.round(Number(text)) : Number(text);
    const bad = text.trim() === "" || !Number.isFinite(v) || v < 0 || v > max;
    setWrong(bad);
    setText(String(bad ? value : v));
    if (!bad && v !== value) onCommit(v);
  };
  return <><input type="number" min={0} max={max} aria-label={label} value={text} onChange={(e) => setText(e.target.value)}
    onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />{wrong && <small className="wrong" role="alert">Use 0 to {max}. Still {value}.</small>}</>;
}

export function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
