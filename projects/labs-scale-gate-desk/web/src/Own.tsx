import { useState } from "react";
import { api, ApiError, type Portfolio } from "./api";

export function Own({ folio, onTake }: { folio: Portfolio; onTake: (p: Portfolio) => Promise<boolean> }) {
  const [csv, setCsv] = useState("");
  const [say, setSay] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const attempt = async (work: () => Promise<string>) => {
    setBusy(true);
    setSay(null);
    try {
      setSay({ ok: true, text: await work() });
    } catch (e) {
      setSay({ ok: false, text: e instanceof ApiError || e instanceof RangeError ? e.message : "That did not work. Try again." });
    }
    setBusy(false);
  };

  const show = () => attempt(async () => {
    setCsv((await api.export(folio)).csv);
    return "These are the bets on this page. Change them here or in a spreadsheet.";
  });
  const take = () => attempt(async () => {
    const next = await api.import(csv, folio);
    if (!(await onTake(next))) throw new RangeError("The table was read, but no plan could be made. The reason stands above the bets.");
    return `${next.bets.length} ${next.bets.length === 1 ? "bet" : "bets"} checked and planned. See the top of the page.`;
  });

  return (
    <section id="own" className="own">
      <h2>Use your own bets</h2>
      <p>
        One line per bet. Press <b>Show the table</b> to get the bets above as a table, change them, and press <b>Check and plan</b>.
        People, shared services and rules stay as they are on this page.
      </p>
      <div className="actions">
        <button disabled={busy} onClick={show}>Show the table</button>
        <label className="button">Open a CSV file
          <input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) attempt(async () => {
              if (f.size > 200_000) throw new RangeError("This file is over 200 KB. A table has at most 20 bets.");
              setCsv(await f.text());
              return `${f.name} is in the box. Press Check and plan.`;
            });
          }} />
        </label>
        <button className="main" disabled={busy || !csv.trim()} onClick={take}>Check and plan</button>
      </div>
      {say && <p role="status" className={say.ok ? "fine" : "error"}>{say.text}</p>}
      <textarea aria-label="Your bets as CSV" rows={8} wrap="off" value={csv} spellCheck={false} onChange={(e) => setCsv(e.target.value)}
        placeholder={"name,asks,hub,benefit_k,target_pct,months,build_eng,update\nClaims letters,transfer,West,900,30,3,2,\"Time fell from 10 hours to 6 hours on 50 cases.\""} />
      <p className="small">The table is sent for the calculation and not kept. This browser remembers the page until you press Reset sample data.</p>
    </section>
  );
}
