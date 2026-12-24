import { useEffect, useRef, useState } from "react";
import { api, ApiError, look, query } from "./api";
import type { Run } from "./App";
import { EffectView, Lines, Upload } from "./Parts";
import type { Desk, Effect } from "./types";

type Preview = { text: string; added: number; changed: number; dropped: number; before: number; cutOff: boolean; effect: Effect };

export function FeedTab({ desk, start, run, working, done }: { desk: Desk; start: string; run: Run; working: boolean; done: (dealer: string) => void }) {
  const [dealer, setDealer] = useState(start || desk.dealers[0].id);
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [sure, setSure] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const result = useRef<HTMLElement>(null);
  useEffect(() => { if (preview || error) result.current?.scrollIntoView({ block: "nearest" }); }, [preview, error]);
  const edit = (t: string) => { setText(t); setPreview(null); setSure(false); setError(null); };
  useEffect(() => {
    let current = true;
    look<{ text: string }>("GET", "/feed" + query({ dealer })).then((f) => current && edit(f.text), (e) => current && setError(e));
    return () => { current = false; };
  }, [dealer]);

  const check = async () => {
    setError(null);
    setSure(false);
    try { setPreview({ text, ...(await look<Omit<Preview, "text">>("POST", "/feed/preview", { dealer, text })) }); }
    catch (e) { setPreview(null); setError(e as ApiError); }
  };

  return (
    <div className="two">
      <section>
        <h2>Inventory feed</h2>
        <label>Dealer<select value={dealer} onChange={(e) => setDealer(e.target.value)}>{desk.dealers.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <p className="hint">This is the full list of vehicles the dealer has. A vehicle that is missing counts as sold and comes off the site.</p>
        <div className="bar"><button disabled={!text.trim()} onClick={check}>Check this feed</button></div>
        <textarea aria-label="Inventory feed" spellCheck={false} rows={22} value={text} onChange={(e) => edit(e.target.value)} />
        <Upload onText={(t, problem) => { edit(t || text); if (problem) setError(new ApiError(0, "size", problem, [])); }} />
      </section>
      <section ref={result}>
        <h2>What it would change</h2>
        {error && <Lines message={error.message} lines={error.lines} />}
        {!preview && !error && <p className="hint">Edit a price or delete some lines, then check the feed.</p>}
        {preview && <>
          <p className="sum">{preview.added} new, {preview.changed} changed, <b>{preview.dropped} of {preview.before} missing</b>.</p>
          {preview.cutOff && <div className="notice bad block">
            <b>This feed looks cut off.</b> It would take {preview.dropped} of {preview.before} vehicles off the site at once.
            <label className="check"><input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />They are really sold</label>
          </div>}
          <button disabled={working || preview.text !== text || (preview.cutOff && !sure) || preview.added + preview.changed + preview.dropped === 0} onClick={async () => {
            if (await run(async () => { await api("POST", "/feed", { dealer, text, confirmDrop: sure, version: desk.version }); return "The feed is loaded. The dealer site has not changed yet."; })) done(dealer);
          }}>Load this feed</button>
          <EffectView desk={desk} effect={preview.effect} />
        </>}
      </section>
    </div>
  );
}
