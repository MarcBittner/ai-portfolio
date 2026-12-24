import { useEffect, useRef, useState } from "react";
import { api, ApiError, look } from "./api";
import type { Run } from "./App";
import { EffectView, Lines, Upload } from "./Parts";
import type { Desk, Effect } from "./types";

type Preview = { text: string; programs: { id: string; before: string; after: string }[]; effect: Effect };

export function BulletinTab({ desk, run, working, done }: { desk: Desk; run: Run; working: boolean; done: () => void }) {
  const [text, setText] = useState("");
  const [stored, setStored] = useState({ current: "", incoming: "" });
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const result = useRef<HTMLElement>(null);
  useEffect(() => { if (preview || error) result.current?.scrollIntoView({ block: "nearest" }); }, [preview, error]);

  const check = async (t: string) => {
    setError(null);
    setPreview(null);
    try { setPreview({ text: t, ...(await look<Omit<Preview, "text">>("POST", "/bulletin/preview", { text: t })) }); }
    catch (e) { setError(e as ApiError); }
  };
  useEffect(() => {
    look<{ current: string; incoming: string }>("GET", "/bulletin").then((b) => {
      setStored(b);
      setPreview(null);
      setText((t) => t && t !== stored.current ? t : b.current);
    }, setError);
  }, [desk.revision, desk.newRevision]); // eslint-disable-line
  const edit = (t: string) => { setText(t); setPreview(null); setError(null); };

  return (
    <div className="two">
      <section>
        <h2>Bulletin text</h2>
        <p className="hint">One program per line. Change an amount, a region or an end date, or paste your own in the same columns. "not with" lists the programs it cannot be combined with.</p>
        <div className="bar">
          {stored.incoming && <button className={preview ? "quiet" : ""} onClick={() => { edit(stored.incoming); check(stored.incoming); }}>Load the factory's correction</button>}
          <button className={stored.incoming ? "quiet" : ""} disabled={!text.trim()} onClick={() => check(text)}>Check what it changes</button>
          <button className="quiet" disabled={text === stored.current} onClick={() => edit(stored.current)}>Back to the one in force</button>
        </div>
        <textarea aria-label="Bulletin text" spellCheck={false} rows={22} value={text} onChange={(e) => edit(e.target.value)} />
        <Upload onText={(t, problem) => { edit(t || text); if (problem) setError(new ApiError(0, "size", problem, [])); }} />
      </section>
      <section ref={result}>
        <h2>What it would change</h2>
        {error && <Lines message={error.message} lines={error.lines} />}
        {!preview && !error && <p className="hint">Nothing goes to a dealer site from here. Check a bulletin first, then apply it, then publish.</p>}
        {preview && <>
          {preview.programs.length === 0 ? <p>This is the same as the bulletin in force.</p> : (
            <ul className="diff">{preview.programs.map((p) => <li key={p.id}><b>{p.id}</b>{p.before && <del>{p.before}</del>}{p.after ? <ins>{p.after}</ins> : <ins>withdrawn</ins>}</li>)}</ul>
          )}
          <button disabled={working || preview.text !== text || preview.programs.length === 0} onClick={async () => {
            if (await run(async () => { await api("POST", "/bulletin", { text, version: desk.version }); return `Revision ${desk.revision + 1} is in force. The dealer sites have not changed yet.`; })) done();
          }}>Apply as revision {desk.revision + 1}</button>
          <EffectView desk={desk} effect={preview.effect} />
        </>}
      </section>
    </div>
  );
}
