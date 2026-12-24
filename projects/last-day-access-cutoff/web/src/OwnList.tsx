import { useState } from "react";
import { readWays, writeWays } from "./engine/csv";
import type { Way } from "./engine/types";
import { download, readFile } from "./files";
import { Errors } from "./Proof";

export function OwnList({ ways, onUse }: { ways: Way[]; onUse: (w: Way[]) => void }) {
  const [text, setText] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [used, setUsed] = useState(false);
  const change = (t: string) => { setText(t); setErrors([]); setUsed(false); };
  const use = () => {
    const r = readWays(text);
    setErrors(r.errors);
    setUsed(!r.errors.length);
    if (!r.errors.length) onUse(r.rows);
  };
  return (
    <section className="panel">
      <h2>Your own list</h2>
      <p>Get the list above as a file, change it to your apps, and bring it back. It stays in this browser tab: the page is not allowed to send anything. A reload keeps it, closing the tab ends it.</p>
      <div className="row">
        <button className="plain" onClick={() => change(writeWays(ways))}>Copy the current list here</button>
        <button className="plain" onClick={() => download("ways-in.csv", writeWays(ways))}>Download the list (CSV)</button>
        <label className="file">Open a list file
          <input type="file" accept=".csv,.txt" onChange={async (e) => {
            try { const t = await readFile(e.target); if (t) change(t); } catch (x) { setErrors([(x as Error).message]); }
          }} />
        </label>
      </div>
      <textarea aria-label="Your list as CSV" rows={6} value={text} onChange={(e) => change(e.target.value)}
        placeholder={"way,kind,records,sign_in,removal,removal_minutes,session_minutes,hands_on_minutes"} />
      <div className="row"><button disabled={!text.trim()} onClick={use}>Use this list</button>{used && <span role="status">In use: see the top of the page.</span>}</div>
      {errors.length > 0 && <Errors list={errors} />}
    </section>
  );
}
