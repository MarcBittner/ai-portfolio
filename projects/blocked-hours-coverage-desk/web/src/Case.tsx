import { useEffect, useState } from "react";
import type { Review } from "./api";

export function Case({ r }: { r: Review }) {
  const [open, setOpen] = useState(false);
  const [said, setSaid] = useState("");
  useEffect(() => setSaid(""), [r]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(r.case.map((c) => `${c.label}\n${c.text}`).join("\n\n")); setSaid("Copied"); }
    catch { setSaid("This browser does not allow copying. Select the text instead."); }
  };
  return (
    <section>
      <h2>The case for your leadership</h2>
      <p className="hint">Half a page in plain words, with the numbers of the plan above. Fixed rules write it, no language model.</p>
      <button className={r.code === "ok" ? "main" : ""} onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Hide the case" : "Write the case"}</button>
      {open && <div className="case"><dl>{r.case.map((c) => <div key={c.label}><dt>{c.label}</dt><dd>{c.text}</dd></div>)}</dl>
        <button onClick={() => void copy()}>Copy the text</button> <span role="status">{said}</span></div>}
    </section>
  );
}
