import { useState } from "react";
import type { Files } from "./types";

const FIELDS: { key: keyof Files; name: string; hint: string }[] = [
  { key: "headlines", name: "Headlines", hint: "story, revision, symbol, published_at, received_at, text" },
  { key: "bars", name: "Prices", hint: "time (bar close), symbol, close" },
  { key: "model", name: "Model", hint: "token, weight" },
];
const LIMIT = 8_000_000;

type Props = { files: Files; own: boolean; onLoad: (f: Files) => Promise<string | null> };

export function OwnData({ files, own, onLoad }: Props) {
  const [draft, setDraft] = useState<Files>(files);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const pick = async (key: keyof Files, file: File | undefined) => {
    if (!file) return;
    if (file.size > LIMIT) return setError(`${file.name} is larger than 8 MB`);
    setError("");
    const text = await file.text();
    setDraft((d) => ({ ...d, [key]: text }));
  };
  const check = async () => {
    setBusy(true);
    setError((await onLoad(draft)) ?? "");
    setBusy(false);
  };

  return (
    <section>
      <h2>Check your own data</h2>
      <p className="lead">
        The rule stays the same; the headlines, prices and word weights can be yours. Edit the three tables or load CSV files. They stay in this browser tab. Times are UTC, like 2026-03-02T14:05Z.
        {own ? " You are looking at your own data." : ""}
      </p>
      <div className="files">
        {FIELDS.map((f) => (
          <div key={f.key}>
            <label htmlFor={f.key}><b>{f.name}</b></label>
            <small>{f.hint}</small>
            <textarea id={f.key} spellCheck={false} value={draft[f.key]} onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} />
            <input type="file" accept=".csv,text/csv,text/plain" aria-label={`${f.name} file`} onChange={(e) => { void pick(f.key, e.target.files?.[0]); e.target.value = ""; }} />
          </div>
        ))}
      </div>
      {error && <p className="error" role="alert">{error}. The data on the page has not changed.</p>}
      <button className="main" onClick={check} disabled={busy}>{busy ? "Checking" : "Check this data"}</button>
    </section>
  );
}
