import { useEffect, useState } from 'react';
import { ProgramView } from './ProgramView';
import { FiguresView, NoteView } from './Sheets';
import { day, days, usd } from './note';
import { managerView, notice, openItems, recordView, testWork, totals, untested, yourView, type Program } from './rules';
import { fresh, useDesk, type State } from './store';

const useHash = () => {
  const [h, set] = useState(location.hash);
  useEffect(() => {
    const on = () => { set(location.hash); window.scrollTo(0, 0); };
    addEventListener('hashchange', on);
    return () => removeEventListener('hashchange', on);
  }, []);
  return h;
};

export const Amount = ({ n }: { n: number }) => <span className={n < 0 ? 'amt neg' : 'amt'}>{usd(n)}</span>;

const swing = (p: Program) => Math.abs(recordView(p).quarter - managerView(p).quarter);

function reasons(p: Program): string {
  const out: string[] = [];
  for (const w of p.work) {
    const t = testWork(w);
    if (t.verdict === 'low') out.push(`${w.name}: ${usd(t.gap)} missing`);
    if (t.verdict === 'high') out.push(`${w.name}: ${usd(-t.gap)} more than the record supports`);
    if (t.verdict === 'unsigned') out.push(`${w.name}: ${usd(w.changeValue)} counted, not signed`);
  }
  const n = notice(p);
  if (n?.state === 'late') out.push(`${n.name} ${days(-n.dueIn)} late`);
  if (n?.state === 'soon') out.push(n.dueIn === 0 ? `${n.name} due today` : `${n.name} due in ${days(n.dueIn)}`);
  if (!out.length) out.push('The record supports the estimate');
  for (const name of untested(p)) out.push(`${name}: too early to test`);
  return out.join('. ');
}

function Division({ s }: { s: State }) {
  const t = totals(s.programs, s.decisions);
  const open = openItems(s.programs, s.decisions, s.date);
  const ranked = [...s.programs].sort((a, b) => swing(b) - swing(a));
  const openBy = (p: Program) => open.filter((i) => i.program.id === p.id).length;
  const first = ranked.find((p) => openBy(p) > 0 && swing(p) > 0);
  const late = open.filter((i) => !i.work).sort((a, b) => notice(a.program)!.dueIn - notice(b.program)!.dueIn)[0];
  const lateBy = late ? notice(late.program)! : null;
  return (
    <main>
      <h1>Which program estimates can you send up?</h1>
      <p className="lead">
        For the director of a radio and engineering services division. Each manager's cost to finish is tested against what the same
        work has cost so far. You decide the difference, then send one number.
      </p>
      <section className="totals" aria-label="Profit this quarter">
        <div><b><Amount n={t.manager} /></b><span>profit this quarter, as the managers report it</span></div>
        <div><b><Amount n={t.record} /></b><span>if the record is right and unsigned work is not counted</span></div>
        <div className="yours"><b><Amount n={t.yours} /></b><span>your forecast. {open.length ? `It holds the managers' figure for each item until you decide it: ${open.length} open.` : 'Every item is decided.'} Plan: {usd(t.plan)}</span></div>
      </section>
      {(first || late) && (
        <section className="calls">
          {first && (
            <p><span>
              <strong>Call first: {first.manager}, {first.name}.</strong> The record moves this quarter
              from {usd(managerView(first).quarter)} to {usd(recordView(first).quarter)}.</span> <a className="go" href={`#/program/${first.id}`}>Open {first.name}</a>
            </p>
          )}
          {late && lateBy && (
            <p><span>
              <strong>{lateBy.dueIn < 0 ? 'Send today' : 'Send soon'}: {lateBy.name.toLowerCase()} for {late.program.name}.</strong>{' '}
              {lateBy.dueIn < 0 ? `It is ${days(-lateBy.dueIn)} late.` : lateBy.dueIn === 0 ? 'It is due today.' : `It is due in ${days(lateBy.dueIn)}.`}</span> <a className="go" href={`#/program/${late.program.id}`}>Open {late.program.name}</a>
            </p>
          )}
        </section>
      )}
      {!open.length && <section className="calls"><p><strong>Every item is decided.</strong> <a href="#/note">Read the forecast note</a></p></section>}
      <div className="scroll">
        <table className="stack division">
          <caption>Profit this quarter by program, largest difference first</caption>
          <thead><tr><th>Program</th><th className="r">Manager</th><th className="r">Record</th><th className="r">Yours</th><th>What the record says</th><th>Open</th></tr></thead>
          <tbody>
            {ranked.map((p) => (
              <tr key={p.id}>
                <td><a href={`#/program/${p.id}`}>{p.name}</a><small>{p.manager}, {p.type}</small></td>
                <td className="r" data-label="Manager"><Amount n={managerView(p).quarter} /></td>
                <td className="r" data-label="Record"><Amount n={recordView(p).quarter} /></td>
                <td className="r" data-label="Yours"><Amount n={yourView(p, s.decisions).quarter} /></td>
                <td className="why">{reasons(p)}</td>
                <td data-label="Open">{openBy(p) || 'none'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}

export function App() {
  const [s, set] = useDesk();
  const hash = useHash();
  const [said, say] = useState('');
  useEffect(() => { if (!said) return; const t = setTimeout(() => say(''), 5000); return () => clearTimeout(t); }, [said]);
  const id = /^#\/program\/(\w+)$/.exec(hash)?.[1];
  const program = s.programs.find((p) => p.id === id);
  const tab = hash.startsWith('#/note') ? 'note' : hash.startsWith('#/figures') ? 'figures' : 'division';
  const link = (to: string, name: string, on: boolean) => <a href={to} aria-current={on ? 'page' : undefined}>{name}</a>;
  return (
    <>
      <header>
        <div className="bar">
          <strong>Program estimate challenge desk</strong>
          <span className="asof">Figures as of {day(s.date)}, {s.own ? 'yours' : 'invented'}</span>
          <nav>
            {link('#/', 'Division', tab === 'division')}
            {link('#/note', 'Forecast note', tab === 'note')}
            {link('#/figures', 'Your figures', tab === 'figures')}
          </nav>
          <button className="quiet" onClick={() => {
            if ((s.own || Object.keys(s.decisions).length > 0) && !confirm('Go back to the sample? Your figures and decisions are deleted.')) return;
            set(fresh()); location.hash = '#/'; say('The sample data is back and all decisions are cleared.'); }}>Reset sample data</button>
        </div>
      </header>
      {program ? <ProgramView key={program.id} s={s} p={program} set={set} say={say} />
        : tab === 'note' ? <NoteView s={s} say={say} />
        : tab === 'figures' ? <FiguresView s={s} set={set} say={say} />
        : <Division s={s} />}
      <footer>Everything is worked out in this browser. No figure you type or load is sent anywhere. The rules are simplified; your controller has the last word on revenue.</footer>
      <div role="status" className={said ? 'toast on' : 'toast'}>{said}</div>
    </>
  );
}

