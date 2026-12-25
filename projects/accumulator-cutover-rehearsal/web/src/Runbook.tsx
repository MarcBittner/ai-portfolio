import { useState } from "react";
import type { Report } from "./types";

export function Runbook({ r }: { r: Report }) {
  const [done, setDone] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(r.runbook); setDone("Copied"); } catch { setDone("The browser did not allow it. Select the text and copy it."); }
    setTimeout(() => setDone(""), 4000);
  };
  return (
    <section>
      <div className="row"><button onClick={copy}>Copy runbook</button><span role="status">{done}</span></div>
      <pre className={`paper ${r.verdict.kind === "go" || r.verdict.kind === "back" ? "" : "draft"}`}>{r.runbook}</pre>
    </section>
  );
}
