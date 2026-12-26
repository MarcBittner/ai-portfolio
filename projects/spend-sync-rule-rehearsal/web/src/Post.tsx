import { useState } from "react";
import type { Book, Cause, Summary } from "./types";
import { CAUSE, entriesCsv, money, monthName, plural, table } from "./words";

export function Post({ book, sum, said, broken, busy, onSend, onPick }: { book: Book; sum: Summary; said: string; broken: boolean; busy: boolean; onSend: (drop: boolean) => void; onPick: (c: Cause) => void }) {
  const [all, setAll] = useState(false);
  const entries = sum.trial.entries;
  const left = table(sum).filter((r) => r.then.length);
  const locked = entries.filter((e) => e.locked).length;
  const save = () => {
    const url = URL.createObjectURL(new Blob([entriesCsv(entries)], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "correcting-entries.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="panel">
      <h2>Post the corrections</h2>
      <p className="soft">A rehearsal. The ledger here is a list in this page, and no ERP is connected.</p>
      {said && <p className={`said ${broken ? "no" : "yes"}`} role="status">{said}</p>}
      {broken ? (
        <>
          <p>Send the same batch again. Each entry carries its id, so the ledger refuses what it already has.</p>
          <button className="main" disabled={busy} onClick={() => onSend(false)}>Send the batch again</button>
        </>
      ) : !sum.ready ? (
        <div className="blocked"><b>Blocked.</b> The page posts only when the replay leaves no fault and a run can be sent again safely.
          <ul>{left.map((r) => <li key={r.cause}><button className="link" onClick={() => onPick(r.cause)}>{CAUSE[r.cause].name}: {r.then.length} left</button></li>)}
            {!sum.trial.safe_to_repeat && <li><button className="link" onClick={() => onPick("run_twice")}>A run that is sent again would post twice</button></li>}</ul></div>
      ) : entries.length ? (
        <>
          <p>{plural(entries.length, "balanced entry", "balanced entries")} into {monthName(book.period)} or later.{locked ? ` ${locked} of them ${locked === 1 ? "corrects" : "correct"} a locked month, which stays as it is.` : ""}</p>
          <div className="row"><button className="main" disabled={busy} onClick={() => onSend(false)}>Post the corrections</button><button disabled={busy || entries.length < 2} onClick={() => onSend(true)}>Post, and cut the connection halfway</button></div>
        </>
      ) : <p>Nothing to post. The ledger says what the rules would write.</p>}
      {entries.length > 0 && (
        <>
          <div className="row between"><h3>{broken ? "Entries that did not arrive" : sum.ready ? "The entries" : "The entries this draft would post"}</h3>{(sum.ready || broken) && <button onClick={save}>Save as CSV</button>}</div>
          <div className="scroll" tabIndex={0} role="region" aria-label="Correcting entries">
            <table className="entries">
              <thead><tr><th>Source</th><th>Month</th><th>Account</th><th>Team</th><th className="num">Debit</th><th className="num">Credit</th></tr></thead>
              <tbody>{(all ? entries : entries.slice(0, 5)).flatMap((e) => e.lines.map((l, i) => (
                <tr key={`${e.key} ${i}`} className={i ? "" : "first"}><td>{i ? "" : <b>{e.ref}</b>}</td><td>{i ? "" : <>{e.period}{e.locked && <small>for {e.locked}, locked</small>}</>}</td><td>{l.account} {book.accounts.find((a) => a.id === l.account)?.name}</td><td>{l.team}</td>
                  <td className="num">{l.amount > 0 ? money(l.amount) : ""}</td><td className="num">{l.amount < 0 ? money(-l.amount) : ""}</td></tr>
              )))}</tbody>
            </table>
          </div>
          {entries.length > 5 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show the first 5 only" : `Show all ${entries.length} entries`}</button>}
        </>
      )}
    </section>
  );
}
