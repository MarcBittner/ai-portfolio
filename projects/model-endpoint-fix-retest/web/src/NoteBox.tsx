import { useEffect, useRef, useState } from "react";
import { writeNote } from "./api";
import type { Ask, Note } from "./types";

export function NoteBox({ ask }: { ask: Ask }) {
  const [note, setNote] = useState<Note>();
  const [say, setSay] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  useEffect(() => { turn.current++; setNote(undefined); setSay(""); setBusy(false); }, [ask]);
  const go = async () => {
    const mine = ++turn.current;
    setBusy(true); setSay("");
    try {
      const got = await writeNote(ask);
      if (mine === turn.current) setNote(got);
    } catch (e) {
      if (mine === turn.current) setSay((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  };
  const copy = () => {
    if (!navigator.clipboard) { setSay("Select the text to copy it."); return; }
    navigator.clipboard.writeText(note!.text).then(() => setSay("Copied."), () => setSay("Select the text to copy it."));
  };
  return (
    <section>
      <h2>The note for the client</h2>
      <button disabled={busy} onClick={go}>{busy ? "Writing…" : "Write the retest note"}</button>
      {note && <><p className="hint"><b>{note.by === "model" ? "Language model." : "Fixed text, no model."}</b> {note.why}</p><pre>{note.text}</pre>
        <button className="plain" onClick={copy}>Copy the text</button></>} <span role="status">{say}</span>
    </section>
  );
}
