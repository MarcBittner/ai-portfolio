import { useEffect, useRef, useState } from "react";
import type { Ask } from "./types";
import { smallLog } from "./view";

const LIMIT = 1_000_000;

export function OwnLog({ ask, inUse, onUse, onBack }: { ask: Ask; inUse: boolean; onUse: (log: string, signal: AbortSignal) => Promise<void>; onBack: () => void }) {
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const leave = useRef<AbortController | null>(null);
  useEffect(() => () => leave.current?.abort(), []);

  // The log is tried first. A log that is refused leaves the page as it was, with the reason next to the field.
  async function use() {
    const stop = leave.current = new AbortController();
    if (new Blob([text]).size > LIMIT) return setNote("The log is larger than 1 MB. Send fewer weeks.");
    setBusy(true); setNote("");
    try { await onUse(text, stop.signal); } catch (e) { if (!stop.signal.aborted) setNote((e as Error).message); }
    setBusy(false);
  }
  async function take(file: File | undefined) {
    if (!file) return;
    if (file.size > LIMIT) return setNote("The file is larger than 1 MB. Send fewer weeks.");
    setNote(""); setText(await file.text());
  }
  return (
    <>
      <p className="max-w-2xl">
        Paste a case log as CSV, one line per closed case. Only {ask.kind.toLowerCase()}s need all the columns. Other work needs week, kind and minutes.
        The log is read, answered and dropped. The server does not keep it. The limit is 1 MB or 10,000 cases.
      </p>
      <p className="my-2 overflow-x-auto rounded-md bg-white p-3 font-mono text-sm">{ask.columns.join(", ")}</p>
      <p className="text-sm text-soft">Outcome is what the person did: {ask.outcomes.join(", ")}.</p>
      <label className="mt-3 block font-semibold">Case log
        <textarea className="field mt-1 font-mono text-sm font-normal" rows={6} value={text} onChange={(e) => { setText(e.target.value); setNote(""); }} placeholder={ask.columns.join(",")} />
      </label>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button className="btn" disabled={busy || !text.trim()} onClick={use}>{busy ? "Reading the log" : "Use this log"}</button>
        <button className="btn-quiet" onClick={() => { setText(smallLog(ask)); setNote(""); }}>Fill in a small example</button>
        <label className="btn-quiet">Open a CSV file<input type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => { void take(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <a className="btn-quiet" href={`/files/${ask.id}-log.csv`}>Download the sample log</a>
        {inUse && <button className="btn-quiet" onClick={onBack}>Go back to the sample</button>}
      </div>
      {note && <p role="alert" className="mt-3 rounded-md bg-rust-pale p-3">{note}</p>}
    </>
  );
}
