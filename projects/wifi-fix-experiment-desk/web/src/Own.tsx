import { useState } from "react";
import { DAY } from "./engine";
import { COLUMNS, endOf, num, parseLog, toCsv } from "./io";
import { sample } from "./sample";
import type { Experiment } from "./sample";

const MAX_OWN = 5, MAX_BYTES = 12_000_000;
/** A text box with more than this makes the browser stand still, so a larger log is held beside it. */
const BOX = 200_000;
export default function Own({ windowDays, count, add }: { windowDays: number; count: number; add: (x: Experiment) => void }) {
  const [name, setName] = useState(""), [people, setPeople] = useState(""), [text, setText] = useState(""), [error, setError] = useState(""), [held, setHeld] = useState("");
  const take = (t: string) => { setHeld(t.length > BOX ? t : ""); setText(t.length > BOX ? "" : t); setError(t.length > MAX_BYTES ? "The log is larger than 12 MB." : ""); };
  const run = () => {
    if (count >= MAX_OWN) return setError(`The page holds ${MAX_OWN} logs of your own. Remove one first.`);
    if (!name.trim()) return setError("Give the test a name.");
    try {
      const log = parseLog(held || text), end = endOf(log);
      add({ id: `own-${Date.now()}`, name: name.trim(), idea: "Your own log.", people: people.split(",").map((p) => p.trim()).filter(Boolean), log, own: true,
        plan: { share: 0.5, minGain: 0.03, window: windowDays, lastDay: Math.floor(end / DAY) * DAY + 28 * DAY, leaveOut: [] }, release: { switchTested: false, oldReads: false, watcher: "", notes: false } });
      take(""); setName(""); setPeople(""); setError("");
    } catch (e) { setError((e as Error).message); }
  };
  return (
    <section>
      <h2>Judge your own test</h2>
      <p>Paste one line per help session. A blank in "called" means no call so far.</p>
      <p><code>{COLUMNS}</code></p>
      <div className="fields"><label>Name of the test<input maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></label><label>Developers, with commas<input maxLength={120} value={people} onChange={(e) => setPeople(e.target.value)} /></label></div>
      {held ? <p className="verdict"><b>A large log is ready:</b> {num(held.split("\n").length)} lines. <button onClick={() => take("")}>Clear it</button></p>
        : <label>Session log<textarea rows={6} spellCheck={false} value={text} onPaste={(e) => { const t = e.clipboardData.getData("text"); if (t.length > BOX) { e.preventDefault(); take(t); } }} onChange={(e) => setText(e.target.value)} /></label>}
      <div className="btns">
        <button className="main" onClick={run}>Judge this log</button>
        <button onClick={() => { const x = sample(Math.floor(Date.now() / DAY) * DAY)[4]; setName("Label camera, second look"); take(toCsv(x.log)); }}>Fill in an example</button>
        <label className="file">Open a CSV file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (!f) return; if (f.size > MAX_BYTES) return setError("The file is larger than 12 MB."); f.text().then((t) => { take(t); setName((n) => n || f.name.replace(/\.\w+$/, "").slice(0, 80)); }, () => setError("The file could not be read.")); }} /></label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
