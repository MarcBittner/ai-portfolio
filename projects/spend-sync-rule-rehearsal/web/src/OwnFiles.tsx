import { useEffect, useState } from "react";
import { type FileTexts, messages, readFiles, writeFiles } from "./api";
import type { Book } from "./types";
import { money, plural } from "./words";

const FILES: { id: keyof FileTexts; name: string; columns: string }[] = [
  { id: "cards", name: "Card charges", columns: "id, date, person, merchant, kind, amount, team. Kinds with rules of their own: airline, hotel, car rental, hardware" },
  { id: "bookings", name: "Travel bookings", columns: "id, booked, travel, person, supplier, kind (flight, hotel or car), amount, team. Optional: status (cancelled)" },
  { id: "people", name: "HR teams", columns: "person, start, team. One line for each move" },
  { id: "ledger", name: "Ledger lines", columns: "ref (the charge or booking id), period, account, team, amount. Leave it empty to see what the live rules would post" },
];

export function OwnFiles({ book, onBook }: { book: Book; onBook: (b: Book) => void }) {
  const [texts, setTexts] = useState<FileTexts>({ cards: "", bookings: "", people: "", ledger: "" });
  const [said, setSaid] = useState<{ good: boolean; lines: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [limit, setLimit] = useState(String(book.equipment_limit / 100));
  const [period, setPeriod] = useState(book.period);
  const [today, setToday] = useState<string>(book.today);
  useEffect(() => setLimit(String(book.equipment_limit / 100)), [book.equipment_limit]);
  useEffect(() => setPeriod(book.period), [book.period]);
  useEffect(() => setToday(book.today), [book.today]);
  const run = async (f: () => Promise<string[]>) => { setBusy(true); try { setSaid({ good: true, lines: await f() }); } catch (e) { setSaid({ good: false, lines: messages(e) }); } finally { setBusy(false); } };
  const show = () => run(async () => { setTexts(await writeFiles(book)); return ["These are the files the page works with now. Change a line and use them."]; });
  const use = () => run(async () => { const b = await readFiles(book, texts); onBook(b);
    const none = b.bookings.length > 0 && !b.cards.some((c) => ["airline", "hotel", "car rental"].includes(c.kind));
    return [`The page now checks ${plural(b.cards.length, "card charge")}, ${plural(b.bookings.length, "booking")} and ${plural(b.ledger.length, "ledger line")}.`,
      ...(none ? ["No card charge has the kind airline, hotel or car rental, so no trip can be found twice. Check the kind column."] : [])]; });
  const cents = Math.round(Number(limit) * 100);
  const good = limit.trim() !== "" && cents >= 1 && cents <= 1e9;
  const goodPeriod = /^20\d\d-(0[1-9]|1[0-2])$/.test(period);
  const first = [...book.cards, ...book.bookings].reduce((last, x) => (x.date > last ? x.date : last), "2015-01-01");
  const goodToday = today >= first && today < "2045";
  const setTime = (next: Partial<Book>) => onBook({ ...book, ...next });
  return (
    <section className="panel">
      <h2>Check your own month</h2>
      <p className="soft">Paste CSV, or cells from a spreadsheet, with the column names in the first line. The files go to the server to be worked out and are not kept there. This browser tab remembers them.</p>
      <div className="fields">
        <label>Month to close<input type="month" placeholder="2026-12" value={period} aria-invalid={!goodPeriod} onChange={(e) => setPeriod(e.target.value)} onBlur={() => goodPeriod && period !== book.period && setTime({ period })} />{!goodPeriod && <small className="no">Write it like 2026-12.</small>}</label>
        <label>Today<input type="date" value={today} min={first} max="2044-12-31" aria-invalid={!goodToday} onChange={(e) => setToday(e.target.value)} onBlur={() => goodToday && today !== book.today && setTime({ today })} />{!goodToday && <small className="no">Not before {first}, the day of the last purchase.</small>}</label>
        <label>Equipment from, $<input inputMode="decimal" value={limit} aria-invalid={!good} onChange={(e) => setLimit(e.target.value)} onBlur={() => good && cents !== book.equipment_limit && setTime({ equipment_limit: cents })} />{!good && <small className="no">Write an amount like 2500, up to {money(1e9)}.</small>}</label>
      </div>
      <details>
        <summary>The accounts that ledger lines may use</summary>
        <p>{book.accounts.map((a) => `${a.id} ${a.name}`).join(", ")}. The chart is fixed in this demo.</p>
      </details>
      <div className="files">
        {FILES.map((f) => <label key={f.id}><b>{f.name}</b><small>{f.columns}</small><textarea rows={6} spellCheck={false} value={texts[f.id]} onChange={(e) => setTexts({ ...texts, [f.id]: e.target.value })} /></label>)}
      </div>
      <div className="row"><button className="main" disabled={busy || !Object.values(texts).some((t) => t.trim())} onClick={() => void use()}>Use these files</button><button disabled={busy} onClick={() => void show()}>Show the current files</button></div>
      {said && <div role="status" className={said.good ? "yes" : "no"}>{said.lines.map((l) => <p key={l}>{l}</p>)}</div>}
    </section>
  );
}
