import { useState } from "react";
import { EXAMPLE } from "../shared/example.ts";
import type { Evidence } from "../shared/types.ts";
import { call } from "./api.ts";
import { Dialog } from "./Dialog.tsx";

export function OwnExport({ onClose, onChecked }: { onClose: () => void; onChecked: (board: Evidence) => void }) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const check = async () => {
    setError("");
    let data: unknown;
    try {
      data = JSON.parse(text);
    } catch (e) {
      setError(`This is not valid JSON. ${(e as Error).message}`);
      return;
    }
    setBusy(true);
    try {
      onChecked((await call("/api/check", data)).board);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  return (
    <Dialog title="Use my own export" onClose={onClose}>
      <p>Paste one JSON file with your Firebase guest documents and the change events in the order they arrived. The server replays the events in temporary tables and keeps nothing. The small example shows the format.</p>
      <div className="row">
        <button onClick={() => { setText(JSON.stringify(EXAMPLE, null, 2)); setError(""); }}>Load a small example</button>
        <input type="file" accept=".json,application/json" aria-label="Choose a JSON file" onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) file.text().then((t) => { setText(t); setError(""); }).catch(() => setError("The file could not be read."));
        }} />
      </div>
      <textarea aria-label="Export as JSON" rows={14} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      {error && <p className="notice bad" role="alert">{error}</p>}
      <div className="row"><button className="primary" disabled={busy || !text.trim()} onClick={() => void check()}>{busy ? "Replaying…" : "Check this export"}</button>
        <span className="small">Up to 60 weddings, 3,000 parties and 3,000 events.</span></div>
    </Dialog>
  );
}
