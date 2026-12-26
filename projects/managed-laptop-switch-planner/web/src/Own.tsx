import { useState } from "react";
import type { Input } from "./engine";
import { COLUMNS, parseLists, toCsv } from "./io";
import type { ListName } from "./io";
import { sample } from "./sample";

const TITLE: Record<ListName, string> = { people: "People", devices: "Devices", signIns: "Sign-ins" };
const HINT: Record<ListName, string> = { people: "From the staff directory. Kind is employee, contractor, service or emergency.", devices: "From the device manager and the asset list. Owner is the value of the person column in the first list.", signIns: "From the sign-in log of the last 30 days. Leave the serial empty when the log has none." };
const NAMES: ListName[] = ["people", "devices", "signIns"], MAX = 8_000_000, BOX = 200_000;

export default function Own({ load }: { load: (i: Input) => void }) {
  const [text, setText] = useState<Record<ListName, string>>({ people: "", devices: "", signIns: "" }), [error, setError] = useState("");
  const put = (k: ListName, t: string) => { if (t.length > MAX) return setError(`${TITLE[k]}: the list is larger than 8 MB.`); setText((x) => ({ ...x, [k]: t })); setError(""); };
  return (
    <section><h2>Plan it for your own company</h2><p>Paste three exports as CSV. The first line names the columns.</p>
      <div className="fields">{NAMES.map((k) => <div key={k}>
        {text[k].length > BOX ? <p className="held"><b>{TITLE[k]}:</b> {text[k].split("\n").length.toLocaleString("en-US")} lines are ready. <button onClick={() => put(k, "")}>Clear {TITLE[k].toLowerCase()}</button></p>
          : <label>{TITLE[k]}<textarea rows={6} spellCheck={false} placeholder={COLUMNS[k]} value={text[k]} onPaste={(e) => { const t = e.clipboardData.getData("text"); if (t.length > BOX) { e.preventDefault(); put(k, t); } }} onChange={(e) => put(k, e.target.value)} /></label>}
        <p className="small">{HINT[k]}</p>
        <label className="file">Open {TITLE[k].toLowerCase()} file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) f.size > MAX ? setError(`${TITLE[k]}: the file is larger than 8 MB.`) : f.text().then((t) => put(k, t), () => setError("The file could not be read.")); }} /></label></div>)}</div>
      <div className="btns"><button className="main" onClick={() => { try { const i = parseLists(text); setError(""); load(i); } catch (e) { setError((e as Error).message); } }}>Plan with these lists</button><button onClick={() => { setText(toCsv(sample(Math.floor(Date.now() / 86_400_000) * 86_400_000))); setError(""); }}>Fill in the sample lists</button></div>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
