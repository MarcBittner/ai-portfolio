import { useState } from "react";
import { useWords } from "./words";

export function CopyButton({ text }: { text: string }) {
  const { w } = useWords();
  const [state, setState] = useState<"" | "copied" | "copy_failed">("");
  return (
    <>
      <button onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setState("copied");
        } catch {
          setState("copy_failed");
        }
        setTimeout(() => setState(""), 3000);
      }}>{w("copy")}</button>
      <span role="status" className="note">{state && w(state)}</span>
    </>
  );
}
