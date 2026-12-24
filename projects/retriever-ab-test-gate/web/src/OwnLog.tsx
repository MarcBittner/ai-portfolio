import { useRef, useState } from "react";
import { call, type Own } from "./api";
import { Answer, RangeBar } from "./App";
import { change, pct, reason, scale, span, whole } from "./view";

export function OwnLog({ smallest, harm, cap }: { smallest: number; harm: number; cap: number | null }) {
  const [text, setText] = useState("");
  const [days, setDays] = useState("14");
  const [got, setGot] = useState<{ own: Own; days: number; smallest: number; harm: number; cap: number | null } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef("");
  latest.current = text;

  const guard = async (work: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const example = () => guard(async () => {
    const r = await fetch("/api/example-log?run=d&few=true", { signal: AbortSignal.timeout(30_000) }).catch(() => null);
    if (!r?.ok) throw new Error("The example could not be read. Try again.");
    setText(await r.text()); setDays("28"); setGot(null);
  });
  const check = () => guard(async () => {
    setGot(null);
    const n = Number(days);
    if (!(n >= 1 && n <= 3650)) throw new Error("Days in the log must be a number from 1 to 3650.");
    if (!text.trim()) throw new Error("Paste a log first, or press Fill in an example.");
    const own = await call<Own>("/api/own-log", { text, days: n, smallest, harm, cap });
    if (latest.current === text) setGot({ own, days: n, smallest, harm, cap });
  });
  const file = (f?: File) => f && guard(async () => {
    if (f.size > 2_800_000) throw new Error("The file is larger than 2.8 MB. Take a sample of people, not of rows.");
    setText(await f.text()); setGot(null);
  });
  const o = got?.own;
  return (
    <section className="panel" aria-label="Your own log">
      <h2>Check your own log</h2>
      <p>One line per save: who, the chance that the post was shown, and whether each retriever found it and gave it a slot. The server reads it and keeps nothing.</p>
      <p><code>person, p_shown, found_now, found_new, slot_now, slot_new, slice</code></p>
      <textarea aria-label="Log as CSV" rows={6} spellCheck={false} value={text} onChange={(e) => { setText(e.target.value); setGot(null); }}
        placeholder={"person,p_shown,found_now,found_new,slot_now,slot_new,slice\nann,0.35,1,0,1,0,older posts"} />
      <div className="row">
        <button onClick={example} disabled={busy}>Fill in an example</button>
        <label className="file">Open a CSV file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => { file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <a href="/api/example-log?run=d" download>Download Run D's full log</a>
        <label>Days in the log<input type="number" min="1" max="3650" value={days} onChange={(e) => setDays(e.target.value)} /></label>
        <button className="main" onClick={check} disabled={busy}>{busy ? "Reading…" : "Check this log"}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {got && o && <div role="status">
        <h3><Answer answer={o.verdict.answer} /> {o.lift && <>{change(o.lift.value)} saves per session ({span(o.lift)})</>}</h3>
        <p>{reason(o.verdict, o.lift, got.days, got.smallest, got.harm)}</p>
        <p>Logged recall {pct(o.logged.value)} against {pct(o.now.logged.value)} for the retriever that serves now. Corrected recall {pct(o.corrected.value, 1)} against {pct(o.now.corrected.value, 1)}.</p>
        <p className="note">{whole(o.log.rows)} saves from {whole(o.log.people)} people, as steady as {whole(o.log.effective)} equal saves. The heaviest save counts {whole(o.log.largest)} times, and the heaviest 1% carry {pct(o.log.top_share)} of the weight. It uses the two limits set at the top{got.cap ? `, and no save counts more than ${whole(got.cap)} times` : ""}.</p>
        <div className="scroll"><table className="own"><thead><tr><th>Slice</th><th className="n">Saves</th><th>Change in saves per session</th></tr></thead>
          <tbody>{o.slices.map((x) => <tr key={x.name}><td>{x.name}</td><td className="n">{whole(x.rows)}</td>
            <td>{x.lift ? <><div className="lift"><strong>{change(x.lift.value)}</strong>
              <RangeBar range={x.lift} at={scale(o.slices.flatMap((y) => (y.lift ? [y.lift] : [])), [got.smallest, -got.harm])} smallest={got.smallest} harm={got.harm} answer="wait" /></div><small>{span(x.lift)}</small></>
              : "The current slots hold no save here"}</td></tr>)}</tbody></table></div>
        {o.slices_left_out > 0 && <p className="note">The {o.slices.length} slices with the most saves. {whole(o.slices_left_out)} more are not shown.</p>}
      </div>}
    </section>
  );
}
