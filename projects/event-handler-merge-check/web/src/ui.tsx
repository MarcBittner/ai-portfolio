import { useState } from "react";
import type { Line } from "./types";
import { gutter } from "./logic";

export function Code({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  const lines = value.split("\n").length;
  return (
    <label><span>{label}</span>
      <div className="code"><pre aria-hidden="true">{gutter(value)}</pre>
        <textarea wrap="off" spellCheck={false} autoCapitalize="off" rows={lines} style={{ height: lines * 20 + 32 }} value={value} onChange={(e) => onChange(e.target.value)} /></div>
    </label>
  );
}

export function Diff({ lines }: { lines: Line[] }) {
  const look: Record<string, string> = { "+": "add", "-": "del", "…": "gap" };
  return <div className="diff" tabIndex={0} aria-label="Changed lines"><div>{lines.map((l, i) => <p key={i} className={look[l.mark]}>{l.mark} {l.text}</p>)}</div></div>;
}

export function Copy({ text, label }: { text: string; label: string }) {
  const [said, say] = useState<string | null>(null);
  return <button onClick={() => {
    const done = navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject(new Error());
    done.then(() => say("Copied"), () => say("Copying is blocked here. Select the text.")).then(() => setTimeout(() => say(null), 2500));
  }}>{said ?? label}</button>;
}
