import { useEffect, useRef, useState } from "react";
import { numberIn } from "./words";

/** Sends a number on when it is complete, so a half-typed one is never judged. */
export function NumberField({ label, value, max, whole, onSet }: { label: string; value: number; max: number; whole?: boolean; onSet: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = numberIn(text, max, whole);
  const send = () => { if (n !== null && n !== value) onSet(n); };
  return <label>{label}<input inputMode="decimal" value={text} aria-invalid={n === null} onChange={(e) => setText(e.target.value)} onBlur={send} onKeyDown={(e) => { if (e.key === "Enter") send(); }} />{n === null && <small className="no">A {whole ? "whole " : ""}number from 0 to {max.toLocaleString("en-US")}.</small>}</label>;
}

/** Sends a date on when typing has paused: a browser reports each half-typed date, such as the year 0002. */
export function DateField({ label, value, onSet }: { label: string; value: string; onSet: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const wait = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => () => clearTimeout(wait.current), []);
  const good = text >= "2020-01-01" && text <= "2040-12-31";
  return <label>{label}<input type="date" min="2020-01-01" max="2040-12-31" value={text} aria-invalid={!good} onChange={(e) => {
    const v = e.target.value;
    setText(v);
    clearTimeout(wait.current);
    if (v >= "2020-01-01" && v <= "2040-12-31" && v !== value) wait.current = setTimeout(() => onSet(v), 700);
  }} />{!good && <small className="no">A date from 2020 to 2040.</small>}</label>;
}
