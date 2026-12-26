import { useState } from "react";
import type { Fix, Limits } from "../engine/advice";
import type { Report } from "../engine/diagnose";
import { sheet, sheetText } from "../engine/sheet";

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, set] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      set("Copied");
    } catch {
      set("Copying is blocked here. Select the text instead.");
    }
    setTimeout(() => set(""), 2500);
  };
  return <button type="button" onClick={copy}>{state || label}</button>;
}

export function Sheet({ r, limits, list, onNext }: { r: Report; limits: Limits; list: Fix[]; onNext?: () => void }) {
  const sections = sheet(r, limits, list);
  const good = r.finding === "clean" || r.finding === "repaired";
  const text = sheetText(sections);
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: good ? "hand-over-note.txt" : "change-sheet.txt" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section id="sheet" className="card">
      <div className="head"><h2>{good ? "Hand-over note" : "Change sheet"}</h2><span><CopyButton text={text} label={good ? "Copy note" : "Copy sheet"} /> <button type="button" onClick={save}>{good ? "Save note" : "Save sheet"}</button></span></div>
      <div className="sheet">
        {sections.map((s) => (
          <div key={s.title}>
            <h3>{s.title}</h3>
            {s.lines.map((l, k) => (l.code ? <pre key={k}>{l.text}</pre> : <p key={k}>{l.text}</p>))}
          </div>
        ))}
      </div>
      {onNext && <p className="row"><button type="button" className="primary" onClick={onNext}>Load the captures after the change</button></p>}
    </section>
  );
}
