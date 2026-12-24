import { useEffect, useState } from "react";
import { getRecord } from "./api";
import type { Review } from "./types";

export function RecordView({ review }: { review: Review }) {
  const [text, setText] = useState("");
  const [note, setNote] = useState("Writing the record…");
  useEffect(() => { getRecord(review).then((t) => { setText(t); setNote(""); }, (e: Error) => setNote(e.message)); }, [review]);
  const copy = () => navigator.clipboard.writeText(text).then(() => setNote("Copied."), () => setNote("The browser refused. Select the text and copy it."));
  const save = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    Object.assign(document.createElement("a"), { href: url, download: `serving-decision-${review.as_of}.md` }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <a href="#/">← All products</a>
      <section className="lead"><h1>Decision record</h1>
        <p>For the council and the audit file: what was decided, on which proof, and what was kept out. The fingerprint changes when any input changes.</p></section>
      <p><button className="primary" disabled={!text} onClick={copy}>Copy record</button> <button disabled={!text} onClick={save}>Download record</button> <span role="status">{note}</span></p>
      <pre className="record">{text}</pre>
    </>
  );
}
