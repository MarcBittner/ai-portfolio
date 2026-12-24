import { useState } from "react";
import { call } from "./api";
import type { Outcome, Review } from "./types";
import type { Work } from "./view";

function download(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/yaml" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Decide({ work, review }: { work: Work; review: Review }) {
  const [out, setOut] = useState<Outcome | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");

  async function decide(action: Outcome["action"]) {
    setOut(null);
    setError("");
    setCopied("");
    try {
      setOut(await call<Outcome>("/api/decide", {
        spec: work.spec, rulings: work.rulings, recorded: work.recorded, submitted: work.submitted, action,
      }));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(out!.text);
      setCopied("Copied.");
    } catch {
      setCopied("This browser does not allow copying. Select the text instead.");
    }
  }

  const ready = review.decision === "approve";
  return (
    <section>
      <h2>Decide</h2>
      <p className="lead">Approving writes the listing record a research team reads. Sending back writes a note for the creator with the
        evidence and your changes. Nothing is sent from here.</p>
      <p className="acts">
        <button className={ready ? "main" : ""} onClick={() => decide("approve")}>Approve for listing</button>
        <button className={ready ? "" : "main"} onClick={() => decide("send_back")}>Send back to creator</button>
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      {out && <div className="outcome">
        <pre>{out.text}</pre>
        <p className="acts">
          <button onClick={copy}>Copy text</button>
          <button onClick={() => download("submission.yaml", out.yaml)}>Download submission YAML</button>
          <span role="status">{copied}</span>
        </p>
      </div>}
    </section>
  );
}
