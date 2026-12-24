import { useState } from "react";

export function Note({ text }: { text: string }) {
  const [copied, setCopied] = useState("");
  const copy = () => Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => setCopied("Copied."), () => setCopied("The browser refused. Select the text instead."));
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    Object.assign(document.createElement("a"), { href: url, download: "decision-note.txt" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section>
      <div className="head">
        <h2>For finance and the client leads</h2>
        <div className="row"><button onClick={copy}>Copy note</button><button onClick={download}>Download note</button><span role="status">{copied}</span></div>
      </div>
      <p className="hint">Written by rules from the plan on the first screen, so it cannot say anything else.</p>
      <pre className="note">{text}</pre>
    </section>
  );
}
