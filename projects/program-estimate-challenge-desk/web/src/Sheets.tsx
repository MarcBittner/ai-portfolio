import { useState } from 'react';
import { copy } from './copy';
import { COLUMNS, parse, toCsv } from './csv';
import { buildNote, days, usd } from './note';
import { notice, openItems, testWork } from './rules';
import type { State } from './store';

export function NoteView({ s, say }: { s: State; say: (t: string) => void }) {
  const note = buildNote(s.programs, s.decisions, s.date);
  return (
    <main>
      <h1>Forecast note</h1>
      {note.ready ? (
        <>
          <p className="lead">One number for the division, with each decision and its reason. Written from the figures by fixed rules.</p>
          <pre className="note">{note.text}</pre>
          <div className="row"><button onClick={() => copy(note.text, say, 'Forecast note copied.')}>Copy forecast note</button></div>
        </>
      ) : (
        <>
          <p className="lead">Not ready: {note.open} {note.open === 1 ? 'item is' : 'items are'} open. Until you decide, the total still holds figures nobody has answered for.</p>
          <ul className="open">
            {openItems(s.programs, s.decisions, s.date).map((i) => {
              const t = i.work && testWork(i.work);
              const n = notice(i.program);
              return (
                <li key={i.key}>
                  <a href={`#/program/${i.program.id}`}>{i.program.name}</a>{': '}
                  {t && i.work ? (t.verdict === 'unsigned' ? `${i.work.name}, ${usd(i.work.changeValue)} not signed` : `${i.work.name}, ${usd(Math.abs(t.gap))} ${t.gap > 0 ? 'missing' : 'more than the record supports'}`)
                    : n && (n.dueIn < 0 ? `${n.name.toLowerCase()} ${days(-n.dueIn)} late` : `${n.name.toLowerCase()} ${n.dueIn === 0 ? 'due today' : `due in ${days(n.dueIn)}`}`)}
                  {i.reopened && ' (open again, its figures changed)'}
                </li>
              );
            })}
          </ul>
        </>
      )}
    </main>
  );
}

export function FiguresView({ s, set, say }: { s: State; set: (f: (s: State) => State) => void; say: (t: string) => void }) {
  const [text, setText] = useState(() => toCsv(s.programs));
  const [date, setDate] = useState(s.date);
  const [errors, setErrors] = useState<string[]>([]);
  const load = () => {
    const r = parse(text);
    const errs = r.ok ? [] : [...r.errors];
    if (!/^\d{4}-\d\d-\d\d$/.test(date)) errs.unshift('Choose the date the figures are from.');
    setErrors(errs);
    if (!r.ok || errs.length) return;
    set(() => ({ date, programs: r.programs, decisions: {}, sure: {}, own: true }));
    say(`${r.programs.length} programs loaded. Decisions are cleared.`);
    location.hash = '#/';
  };
  const save = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([toCsv(s.programs)], { type: 'text/csv' }));
    a.download = 'program-figures.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return (
    <main>
      <h1>Your figures</h1>
      <p className="lead">One row for each piece of work. Paste from a spreadsheet or load a .csv file. It is read in this browser and not sent anywhere. Testing new figures clears your decisions.</p>
      <label className="field">Figures as of<input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
      <label className="field">Table<textarea spellCheck={false} rows={14} wrap="off" value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="row">
        <button onClick={load}>Test these figures</button>
        <label className="file">Load a .csv file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = '';
          if (!f) return;
          if (f.size > 1_000_000) return setErrors(['The file is larger than 1 MB.']);
          setText(await f.text());
          setErrors([]);
          say(`${f.name.slice(0, 40)} is in the box. Press "Test these figures".`);
        }} /></label>
        <button className="quiet" onClick={save}>Save current figures as .csv</button>
      </div>
      {errors.length > 0 && (
        <div className="err" role="alert"><p>Nothing was loaded. The figures from before are still in place.</p>
          <ul>{errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 12 && <p>And {errors.length - 12} more.</p>}</div>
      )}
      <h2>What the columns mean</h2>
      <div className="scroll"><table><thead><tr><th>Column</th><th>Meaning</th></tr></thead><tbody>
        {COLUMNS.map((c) => <tr key={c}><td><code>{c}</code></td><td>{MEANING[c]}</td></tr>)}
      </tbody></table></div>
    </main>
  );
}

const MEANING: Record<(typeof COLUMNS)[number], string> = {
  program: 'Name of the program or task order', manager: 'Program manager', type: 'FFP, T&M or CPFF',
  signed_value: 'Signed price (FFP), ceiling (T&M), or estimated cost plus fee (CPFF)', fee: 'Fixed fee, CPFF only',
  allotted: 'Money the customer has put on the contract so far, CPFF only. Leave empty if it is fully funded', billed: 'Billed to date, T&M only',
  profit_booked: 'Profit booked up to the last quarter close', quarter_plan: 'Profit planned for this quarter', burn_month: 'Cost of a usual month, for the notice dates',
  work: 'Piece of work', authority: 'signed, or unsigned for work ahead of a contract change', units: 'Units planned: sites, kits, tickets',
  accepted: 'Units the customer has accepted', in_progress: 'Units under way, counted as half', spent: 'Cost to date', to_go: "The manager's cost to finish",
  units_last: 'Units earned at the last quarter close', spent_last: 'Cost at the last quarter close',
  change_value: 'What the unsigned change would bring', stop_cost: 'Cost to stop the unsigned work and start again',
};
