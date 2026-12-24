import { useState } from "react";
import { call } from "./api";
import type { Desk, Lang } from "./types";
import { WORDS } from "./words";

export function FileTab({ file, lang, explain, onRead }: { file: string; lang: Lang; explain: (e: unknown) => string[]; onRead: (file: string) => void }) {
  const t = WORDS[lang];
  const [text, setText] = useState(file);
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const read = async (value: string) => {
    if (value.length > 60_000) { setProblems([t.big]); return; }
    setBusy(true);
    try { await call<Desk>("/api/desk", { file: value }); setProblems([]); onRead(value); } catch (e) { setProblems(explain(e)); }
    setBusy(false);
  };
  const open = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 240_000) { setProblems([t.big]); return; }
    const value = await f.text();
    setText(value);
    await read(value);
  };
  return (
    <section>
      <h2>{t.screen.file.name}</h2>
      <p>{t.fileIntro}</p>
      {problems.length > 0 && <div className="alert" role="alert"><b>{t.notChanged}</b><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
      <label className="field"><span>YAML</span><textarea className="code" rows={24} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <p className="buttons"><button className="main" disabled={busy} onClick={() => void read(text)}>{t.read}</button>
        <label className="file">{t.open}<input type="file" accept=".yaml,.yml,text/plain" onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label></p>
    </section>
  );
}
