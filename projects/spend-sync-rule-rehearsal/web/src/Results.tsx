import { useState } from "react";
import type { Book, Summary } from "./types";
import { money, monthName, note } from "./words";

export function Teams({ sum, period }: { sum: Summary; period: string }) {
  return (
    <section className="panel">
      <h2>What each team pays in {monthName(period)}</h2>
      <div className="scroll" tabIndex={0} role="region" aria-label="Spend by team">
        <table className="teams">
          <thead><tr><th>Team</th><th className="num">Ledger now</th><th className="num">With draft rules</th><th className="num">Change</th></tr></thead>
          <tbody>{sum.teams.map((t) => <tr key={t.team}><th scope="row">{t.team}</th><td className="num">{money(t.now)}</td><td className="num">{money(t.then)}</td><td className="num">{t.then === t.now ? "" : money(t.then - t.now)}</td></tr>)}
            <tr className="first"><th scope="row">All</th><td className="num"><b>{money(sum.now.spend)}</b></td><td className="num"><b>{money(sum.trial.spend)}</b></td><td className="num"><b>{sum.trial.spend === sum.now.spend ? "" : money(sum.trial.spend - sum.now.spend)}</b></td></tr></tbody>
        </table>
      </div>
      <p className="soft">Expense accounts only. Equipment and prepaid travel leave this table.{sum.trial.earlier !== 0 && ` With the draft rules, ${money(sum.trial.earlier)} of the total corrects an earlier, locked month.`}</p>
    </section>
  );
}

export function Note({ book, sum }: { book: Book; sum: Summary }) {
  const text = note(book, sum);
  const [said, setSaid] = useState("");
  const copy = async () => { try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow it. Select the text and copy it."); } };
  return (
    <section className="panel">
      <div className="row between"><h2>Note for the controller</h2><button onClick={copy}>Copy the note</button></div>
      {said && <p className="soft" role="status">{said}</p>}
      <pre>{text}</pre>
    </section>
  );
}
