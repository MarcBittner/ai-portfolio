import { useState } from "react";
import { type FileTexts, messages, readFiles, writeFiles } from "./api";
import type { Book } from "./types";

const FILES: { id: keyof FileTexts; name: string; columns: string }[] = [
  { id: "cards", name: "Card charges", columns: "id, date, person, merchant, kind, amount, team" },
  { id: "bookings", name: "Travel bookings", columns: "id, booked, travel, person, supplier, kind (flight, hotel or car), amount, team, status" },
  { id: "people", name: "HR teams", columns: "person, start, team. One line for each move" },
  { id: "ledger", name: "Ledger lines", columns: "ref (the charge or booking id), period, account, team, amount. Leave it empty to see what the live rules would post" },
];

export function OwnFiles({ book, onBook }: { book: Book; onBook: (b: Book) => void }) {
  const [texts, setTexts] = useState<FileTexts>({ cards: "", bookings: "", people: "", ledger: "" });
  const [said, setSaid] = useState<{ good: boolean; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [limit, setLimit] = useState(String(book.equipment_limit / 100));
  const run = async (f: () => Promise<string[]>) => { setBusy(true); try { setSaid({ good: true, lines: await f() }); } catch (e) { setSaid({ good: false, lines: messages(e) }); } finally { setBusy(false); } };
  const show = () => run(async () => { setTexts(await writeFiles(book)); return ["These are the files the page works with now. Change a line and use them."]; });
  const use = () => run(async () => { const b = await readFiles(book, texts); onBook(b); return [`The page now checks ${b.cards.length} card charges, ${b.bookings.length} bookings and ${b.ledger.length} ledger lines.`]; });
  const cents = Math.round(Number(limit) * 100);
  const good = limit.trim() !== "" && cents >= 1 && cents <= 1e9;
  const setTime = (next: Partial<Book>) => onBook({ ...book, ...next });
  return (
    <section className="panel">
      <h2>Check your own month</h2>
      <p className="soft">Paste CSV, or cells from a spreadsheet, with the column names in the first line. The files go to the server to be worked out and are not kept there. This browser tab remembers them.</p>
      <div className="fields">
        <label>Month to close<input type="month" value={book.period} onChange={(e) => /^20\d\d-\d\d$/.test(e.target.value) && setTime({ period: e.target.value })} /></label>
        <label>Today<input type="date" value={book.today} onChange={(e) => e.target.value > "2015" && e.target.value < "2045" && setTime({ today: e.target.value })} /></label>
        <label>Equipment from, $<input inputMode="decimal" value={limit} aria-invalid={!good} onChange={(e) => setLimit(e.target.value)} onBlur={() => good && cents !== book.equipment_limit && setTime({ equipment_limit: cents })} /></label>
      </div>
      <div className="files">
        {FILES.map((f) => <label key={f.id}><b>{f.name}</b><small>{f.columns}</small><textarea rows={6} spellCheck={false} value={texts[f.id]} onChange={(e) => setTexts({ ...texts, [f.id]: e.target.value })} /></label>)}
      </div>
      <div className="row"><button className="main" disabled={busy || !Object.values(texts).some((t) => t.trim())} onClick={() => void use()}>Use these files</button><button disabled={busy} onClick={() => void show()}>Show the current files</button></div>
      {said && <div role="status" className={said.good ? "yes" : "no"}>{said.lines.map((l) => <p key={l}>{l}</p>)}</div>}
    </section>
  );
}
