import { useState } from "react";
import type { Ask } from "./types";
import { smallLog } from "./view";

export function OwnLog({ ask, inUse, onUse, onBack }: { ask: Ask; inUse: boolean; onUse: (log: string) => void; onBack: () => void }) {
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  async function take(file: File | undefined) {
    if (!file) return;
    if (file.size > 2_000_000) return setNote("The file is larger than 2 MB. Send fewer weeks.");
    setNote(""); setText(await file.text());
  }
  return (
    <>
      <p className="max-w-2xl">
        Paste a case log as CSV, one line per closed case. Only {ask.kind.toLowerCase()}s need all the columns. Other work needs week, kind and minutes.
        The log is read, answered and dropped. The server does not keep it.
      </p>
      <p className="my-2 overflow-x-auto rounded-md bg-white p-3 font-mono text-sm">{ask.columns.join(", ")}</p>
      <p className="text-sm text-soft">Outcome is what the person did: {ask.outcomes.join(", ")}.</p>
      <label className="mt-3 block font-semibold">Case log
        <textarea className="field mt-1 font-mono text-sm font-normal" rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder={ask.columns.join(",")} />
      </label>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button className="btn" disabled={!text.trim()} onClick={() => onUse(text)}>Use this log</button>
        <button className="btn-quiet" onClick={() => setText(smallLog(ask))}>Fill in a small example</button>
        <label className="btn-quiet">Open a CSV file<input type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <a className="btn-quiet" href={`/files/${ask.id}-log.csv`}>Download the sample log</a>
        {inUse && <button className="btn-quiet" onClick={onBack}>Go back to the sample</button>}
      </div>
      {note && <p role="alert" className="mt-3 rounded-md bg-rust-pale p-3">{note}</p>}
    </>
  );
}
