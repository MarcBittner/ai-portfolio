import { useState } from "react";

export function Copy({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState<"" | "done" | "failed">("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setState("done"); } catch { setState("failed"); }
    setTimeout(() => setState(""), 2500);
  };
  return <button className="quiet" onClick={copy} aria-live="polite">{state === "done" ? "Copied" : state === "failed" ? "Select the text to copy it" : label}</button>;
}
