import { useState } from "react";
import { post, Refused } from "./api";
import type { Desk } from "./types";
import { pct, REASON, whole } from "./view";

export function Ledger({ csv, desk, onRead }: { csv: string; desk: Desk; onRead: (csv: string, store: string) => void }) {
  const [text, setText] = useState(csv);
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const out = desk.tests.filter((t) => !t.used).length;

  const read = async (value: string) => {
    setBusy(true);
    try {
      const d = await post<Desk>("/api/desk", { csv: value });
      setProblems([]);
      onRead(value, d.store.name);
    } catch (e) { setProblems(e instanceof Refused ? e.problems : [String(e)]); }
    setBusy(false);
  };
  const upload = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 100_000) { setProblems(["The file is over 100 KB. This desk reads up to 200 tests."]); return; }
    const t = await f.text();
    setText(t);
    await read(t);
  };

  return (
    <>
      <section>
        <h2>{desk.tests.length} tests, {out} of them left out for {desk.store.name}</h2>
        <div className="scroll tall">
          <table className="stack">
            <thead><tr><th>Test</th><th className="n">Ended</th><th>Store</th><th>Change</th><th className="n">Visitors A / B</th><th className="n">Orders A / B</th>
              <th className="n">Measured</th><th>Used?</th></tr></thead>
            <tbody>{desk.tests.map((t) => (
              <tr key={t.test_id} className={t.used ? "" : "off"}>
                <td><b>{t.test_id}</b></td><td className="n" data-label="Ended">{t.ended}</td><td data-label="Store">{t.store}{t.shared ? "" : " (private)"}</td><td data-label="Change">{t.play}</td>
                <td className="n" data-label="Visitors A / B">{whole(t.visitors_a)} / {whole(t.visitors_b)}</td><td className="n" data-label="Orders A / B">{whole(t.orders_a)} / {whole(t.orders_b)}</td>
                <td className="n" data-label="Measured">{t.raw === null ? "no orders" : pct(t.raw)}</td>
                <td className="why" data-label="Used?">{t.used ? (t.warning ? REASON[t.warning] : "Yes") : REASON[t.reason]}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </section>
      <section className="own">
        <h2>Use your own ledger</h2>
        <p>One line per finished test, up to 200 tests. Traffic is taken as planned 50/50. <code>source</code> is log or case_study,{" "}
          <code>shared</code> is yes or no. One no makes the whole store private.</p>
        <label className="field wide"><span>Ledger as CSV</span>
          <textarea rows={9} spellCheck={false} maxLength={100000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <div className="chips">
          <button className="main" disabled={busy} onClick={() => void read(text)}>Read this ledger</button>
          <label className="file">Open a CSV file<input type="file" accept=".csv,text/csv,text/plain"
            onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
        </div>
        {problems.length > 0 && <div className="alert" role="alert"><b>The ledger was not changed.</b><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
      </section>
    </>
  );
}
