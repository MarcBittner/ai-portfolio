import { useState } from "react";

/** Copies text. Where the browser refuses, it shows the text to copy by hand. */
export function Copy({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState<{ text: string; ok: boolean } | null>(null);
  const state = done?.text === text ? done : null;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setDone({ text, ok: true });
    } catch {
      setDone({ text, ok: false });
    }
  };
  return (
    <span className="copy">
      <button onClick={copy}>{state?.ok ? "Copied" : label}</button>
      {state && !state.ok && <textarea readOnly rows={8} value={text} aria-label="Text to copy" onFocus={(e) => e.target.select()} />}
    </span>
  );
}
