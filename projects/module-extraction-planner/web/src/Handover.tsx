import { useState } from "react";
import type { Module } from "./api";

export function Handover({ module }: { module: Module }) {
  const files: Record<string, string> = {
    [`${module.name}-decision.md`]: module.note,
    ...Object.fromEntries(Object.entries(module.contracts).map(([k, v]) => [`${k}.openapi.yaml`, v])),
  };
  const [open, setOpen] = useState("");
  const [said, setSaid] = useState("");
  const name = open in files ? open : Object.keys(files)[0];

  const copy = async () => {
    try { await navigator.clipboard.writeText(files[name]); setSaid("Copied."); } catch { setSaid("The browser refused. Use Download."); }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([files[name]], { type: "text/plain" }));
    Object.assign(document.createElement("a"), { href: url, download: name }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setSaid(`Download of ${name} started.`);
  };
  return (
    <section aria-labelledby="handover-title">
      <h3 id="handover-title">What you hand over</h3>
      <p className="hint">The decision for Product, and a first OpenAPI file for each side that has to answer the other.</p>
      <div className="row">
        {Object.keys(files).map((f) => (
          <button type="button" key={f} aria-pressed={f === name} onClick={() => { setOpen(f); setSaid(""); }}>{f}</button>
        ))}
      </div>
      <pre className="file" tabIndex={0}>{files[name]}</pre>
      <div className="row"><button type="button" onClick={copy}>Copy</button><button type="button" onClick={download}>Download</button>
        <span role="status" className="hint">{said}</span></div>
    </section>
  );
}
