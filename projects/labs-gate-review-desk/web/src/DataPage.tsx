import { useEffect, useState } from "react";
import { ApiError, call } from "./api";
import type { Bet, Edit, Plan, Review } from "./types";

const MAX_FILE = 1_000_000;

export function DataPage({ review, change }: { review: Review; change: (edit: Edit) => void }) {
  const [bets, setBets] = useState("");
  const [log, setLog] = useState(review.log);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let on = true;
    setLog(review.log);
    call<{ csv: string }>("/api/bets-to-csv", { bets: review.bets }).then((d) => on && setBets(d.csv), (e: ApiError) => on && setError(e.message));
    return () => { on = false; };
  }, [review]);

  const file = (put: (t: string) => void) => async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (f.size > MAX_FILE) return setError(`${f.name} is larger than 1 MB.`);
    setError("");
    put(await f.text());
  };
  const use = async () => {
    setBusy(true); setError("");
    try {
      const { bets: list } = await call<{ bets: Bet[] }>("/api/bets-from-csv", { csv: bets });
      const next = { ...review, bets: list, log, calls: {} };
      await call<Plan>("/api/review", next);
      change(() => next);
      location.hash = "#/";
    } catch (e) {
      setError((e as ApiError).message);
    }
    setBusy(false);
  };

  return (
    <section>
      <h1>Your own data</h1>
      <p>Two tables, as CSV or pasted from a spreadsheet. They start with what is loaded now, so you can see the columns.
        The server reads them to work out the plan and keeps no copy.</p>
      <h2>1. The log</h2>
      <p className="muted">One line per answer: week number, id of the bet, login, <code>kept</code> or <code>reworked</code>, model cost. Up to 20,000 lines.</p>
      <label className="file">Load a log file <input type="file" accept=".csv,.tsv,.txt" onChange={file(setLog)} /></label>
      <textarea aria-label="Log" rows={9} spellCheck={false} wrap="off" value={log} onChange={(e) => setLog(e.target.value)} />
      <h2>2. The list of bets</h2>
      <p className="muted">One line per bet, up to 14. Logins in <code>squad_logins</code> are left out of the count. Split several entries in a cell with a semicolon.</p>
      <label className="file">Load a file of bets <input type="file" accept=".csv,.tsv,.txt" onChange={file(setBets)} /></label>
      <textarea aria-label="List of bets" rows={9} spellCheck={false} wrap="off" value={bets} onChange={(e) => setBets(e.target.value)} />
      {error && <p className="bad" role="alert">{error}</p>}
      <button className="main" onClick={use} disabled={busy}>{busy ? "Checking…" : "Check and use this data"}</button>
    </section>
  );
}
