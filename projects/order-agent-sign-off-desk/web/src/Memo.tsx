import { useState } from "react";
import type { Replay } from "./types";

export function Memo({ r }: { r: Replay }) {
  const [done, setDone] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(r.memo.text);
      setDone("Copied");
    } catch {
      setDone("The browser did not allow it. Select the text and copy it.");
    }
    setTimeout(() => setDone(""), 4000);
  };
  return (
    <section>
      <div className="top"><h2>Memo to the sponsor</h2><div className="row"><span role="status">{done}</span><button onClick={copy}>Copy memo</button></div></div>
      <p className="hint">Written by code from the numbers above. No model takes part.</p>
      <pre className={`memo ${r.memo.ready ? "" : "draft"}`}>{r.memo.text}</pre>
    </section>
  );
}
