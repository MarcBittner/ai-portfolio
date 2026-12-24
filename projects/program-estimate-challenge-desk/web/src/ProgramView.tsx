import { useState } from 'react';
import { Amount } from './App';
import { copy } from './copy';
import { editFault, money, type EditField } from './csv';
import { day, days, each, noticeText, usd } from './note';
import {
  addDays, breakEvenUnitCost, liveDecision, managerView, MIN_REASON, neededConfidence, notice, noticeKey, noticeStamp, openItems, quarterEffect,
  recordView, stamp, testWork, untested, workKey, yourView, type Decision, type Program, type Work,
} from './rules';
import type { State } from './store';

type Set = (f: (s: State) => State) => void;
interface Props { s: State; p: Program; set: Set; say: (t: string) => void }

const TYPE_RULE = {
  FFP: 'Fixed price: each extra dollar of cost comes out of profit. Once a loss is expected, all of it belongs in this quarter.',
  'CPFF': 'Cost plus fixed fee: extra cost is reimbursed and the fee stays the same, so the fee is only earned more slowly. Cost past the money allotted is yours.',
  'T&M': 'Time and materials: more hours bring more billing until the ceiling. Past the ceiling, each hour is yours.',
};

/** Every input of the quarter's profit that the table below does not show, and the rule that uses it. */
function basis(p: Program): string {
  const booked = `Profit booked by the last close is ${usd(p.profitBooked)}; this quarter is profit to date minus that.`;
  if (p.type === 'FFP') return `Signed price ${usd(p.signedValue)}. Profit to date is profit at completion times the share of the cost already spent. ${booked}`;
  if (p.type === 'CPFF') return `Signed value ${usd(p.signedValue)}, of which ${usd(p.fee)} fee; ${usd(p.allotted || p.signedValue)} is allotted. Profit to date is the fee times the share of the cost already spent. ${booked}`;
  return `Ceiling ${usd(p.signedValue)}, billed ${usd(p.billed)}. Profit to date is billed minus spent. ${booked}`;
}

const signedUsd = (n: number) => (Math.abs(n) < 500 ? 'no change' : `${n > 0 ? '+' : ''}${usd(n)}`);

function WithReason({ label, hint, onSave, onCancel, children, min = MIN_REASON }: {
  label: string; hint: string; onSave: (reason: string) => string | null; onCancel: () => void; children?: React.ReactNode; min?: number;
}) {
  const [text, setText] = useState('');
  const [err, setErr] = useState('');
  return (
    <form className="reason" onSubmit={(e) => {
      e.preventDefault();
      if (text.trim().length < min) return setErr(min > 3 ? `Write at least ${min} characters. This line goes into the forecast note.` : 'Fill this in first.');
      setErr(onSave(text.trim()) ?? '');
    }}>
      {children}
      <label>{label}<input autoFocus={!children} value={text} maxLength={200} placeholder={hint} onChange={(e) => setText(e.target.value)} /></label>
      <div className="row"><button type="submit">Save decision</button><button type="button" className="quiet" onClick={onCancel}>Cancel</button></div>
      {err && <p className="err" role="alert">{err}</p>}
    </form>
  );
}

function said(d: Decision, w: Work): string {
  const t = testWork(w);
  switch (d.kind) {
    case 'record': return `You use the record: ${usd(t.recordToGo)} to go.`;
    case 'manager': return `You accept the manager's ${usd(w.toGo)}. Reason: ${d.reason}`;
    case 'own': return `You set ${each(d.unitCost)} each, ${usd(d.unitCost * t.left)} to go. Reason: ${d.reason}`;
    case 'stop': return `Work stops until the change is signed. Stopping costs ${usd(w.stopCost)}; ${usd(w.changeValue)} is not counted.`;
    case 'keep': return `Work goes on unsigned. ${usd(w.changeValue)} is not counted. Reason: ${d.reason}`;
    case 'signed': return `Signed as ${d.mod}. ${usd(w.changeValue)} is counted.`;
    default: return '';
  }
}

function Item({ s, p, w, set }: Omit<Props, 'say'> & { w: Work }) {
  const [form, setForm] = useState<'' | 'manager' | 'own' | 'keep' | 'signed'>('');
  const [own, setOwn] = useState('');
  const key = workKey(p, w);
  const on = stamp(w);
  const t = testWork(w);
  const live = liveDecision(p, w, s.decisions);
  const decide = (d: Decision) => { set((x) => ({ ...x, decisions: { ...x.decisions, [key]: d } })); setForm(''); };
  const undo = () => set((x) => { const decisions = { ...x.decisions }; delete decisions[key]; return { ...x, decisions }; });
  const effect = (d: Decision) => signedUsd(quarterEffect(p, w, s.decisions, d));
  const goOn = (s.sure[key] ?? 50) / 100 > neededConfidence(w);
  const reopened = !live && s.decisions[key];

  const body = t.verdict === 'unsigned' ? <Unsigned /> : <Gap />;

  function Gap() {
    const f = yourView(p, s.decisions);
    const toGoNow = live?.kind === 'record' ? t.recordToGo : live?.kind === 'own' ? t.left * live.unitCost : w.toGo;
    const even = p.type === 'FFP' ? breakEvenUnitCost(f, toGoNow, t.left) : null;
    const count = `${t.rate!.count} ${t.rate!.basis === 'quarter' ? 'earned this quarter' : 'earned so far'}`;
    return (
      <>
        <dl className="compare">
          <div><dt>Manager says the {t.left} left will cost {usd(w.toGo)}</dt><dd>{t.managerUnitCost === null ? 'nothing left' : <>{each(t.managerUnitCost)} <i>each</i></>}</dd></div>
          <div><dt>The {count} cost {usd(t.rate!.unitCost * t.rate!.count)}</dt><dd>{each(t.rate!.unitCost)} <i>each</i></dd></div>
          <div><dt>{t.gap > 0 ? 'Missing from the estimate' : 'More than the record supports'}</dt><dd>{usd(Math.abs(t.gap))}</dd></div>
          {even !== null && <div><dt>Break-even in your forecast, if they cost at most</dt><dd>{even < 0 ? 'not possible' : <>{each(even)} <i>each</i></>}</dd></div>}
        </dl>
        <p className="ask"><strong>Ask {p.manager}:</strong> {t.gap > 0
          ? `What is different about the ones that are left, and who has agreed to do them at ${each(t.managerUnitCost ?? 0)}?`
          : t.left > 0 ? 'Which risk is the extra money for? If there is one, name it and keep it. If not, it is hidden profit.' : 'Every unit is accepted. What is the rest of the money for?'}</p>
      </>
    );
  }

  function Unsigned() {
    return (
      <p>
        {usd(w.spent)} is spent and {usd(w.toGo)} is still to go on work that has no signed change. {p.manager} counts its {usd(w.changeValue)} as
        revenue. Only the contracting officer can sign it. The record counts the cost and not the revenue.
        {!live && ' Your forecast still holds both until you decide.'}
      </p>
    );
  }

  return (
    <article className={live ? 'item decided' : 'item'}>
      <h3>{w.name}<span className="tag">{live ? 'Decided' : reopened ? 'Open again' : 'Open'}</span></h3>
      {reopened && <p className="err">The figures under your earlier decision changed, so it no longer counts. Decide again.</p>}
      {body}
      {t.verdict === 'unsigned' && !live && <Sure s={s} w={w} k={key} set={set} />}
      {live ? (
        <div className="row"><p className="said">{said(live, w)}</p><button className="quiet" onClick={undo}>Undo</button></div>
      ) : form === 'manager' ? (
        <WithReason label="Why the manager is right" hint="for example: the crew price is fixed in a signed subcontract" onCancel={() => setForm('')}
          onSave={(reason) => { decide({ kind: 'manager', reason, on }); return null; }} />
      ) : form === 'own' ? (
        <WithReason label="Why this figure" hint="for example: the last sites need no new shelters" onCancel={() => setForm('')}
          onSave={(reason) => {
            const unitCost = money(own);
            if (!own.trim() || Number.isNaN(unitCost) || unitCost < 0 || unitCost > 1e9) return 'The cost must be a number, for example 240000.';
            decide({ kind: 'own', unitCost, reason, on });
            return null;
          }}>
          <label>Cost for each one left, in dollars<input inputMode="decimal" value={own} maxLength={15} placeholder="240000" onChange={(e) => setOwn(e.target.value)} /></label>
        </WithReason>
      ) : form === 'keep' ? (
        <WithReason label="Why the work goes on unsigned" hint="for example: the outage window closes on Friday" onCancel={() => setForm('')}
          onSave={(reason) => { decide({ kind: 'keep', reason, on }); return null; }} />
      ) : form === 'signed' ? (
        <WithReason label="Modification number" hint="for example: P00007" min={3} onCancel={() => setForm('')}
          onSave={(mod) => { decide({ kind: 'signed', mod: mod.slice(0, 40), on }); return null; }} />
      ) : t.verdict === 'unsigned' ? (
        <div className="row">
          <button className={goOn ? 'second' : ''} onClick={() => decide({ kind: 'stop', on })}>Stop until signed <small>quarter {effect({ kind: 'stop', on })}</small></button>
          <button className={goOn ? '' : 'second'} onClick={() => setForm('keep')}>Keep working <small>quarter {effect({ kind: 'keep', reason: '', on })}</small></button>
          <button className="second" onClick={() => setForm('signed')}>It is signed</button>
        </div>
      ) : (
        <div className="row">
          <button onClick={() => decide({ kind: 'record', on })}>Use the record <small>quarter {effect({ kind: 'record', on })}</small></button>
          <button className="second" onClick={() => setForm('manager')}>Accept the manager's figure</button>
          {t.left > 0 && <button className="second" onClick={() => setForm('own')}>Set my own</button>}
        </div>
      )}
    </article>
  );
}

function Sure({ s, w, k, set }: { s: State; w: Work; k: string; set: Set }) {
  const need = neededConfidence(w);
  const pct = s.sure[k] ?? 50;
  const [draft, setDraft] = useState<string | null>(null);
  const q = pct / 100;
  const keep = q * w.changeValue - w.toGo;
  const stop = q * (w.changeValue - w.toGo) - w.stopCost;
  return (
    <div className="sure">
      <label>How sure are you that it will be signed?
        <span className="pct"><input type="number" min={0} max={100} value={draft ?? pct} onBlur={() => setDraft(null)} onChange={(e) => {
          setDraft(e.target.value);
          const v = Math.min(100, Math.max(0, Math.round(Number(e.target.value) || 0)));
          set((x) => ({ ...x, sure: { ...x.sure, [k]: v } }));
        }} /> %</span>
      </label>
      <p>
        <strong>{q > need ? 'Keep working.' : 'Stop until it is signed.'}</strong> Going on is worth it only
        above {Math.round(need * 100)}%. At {pct}%, going on is worth {usd(keep)} from here and stopping {usd(stop)}, because
        stopping costs {usd(w.stopCost)} and going on puts {usd(w.toGo)} at risk.
      </p>
    </div>
  );
}

function NoticeItem({ s, p, set, say }: Props) {
  const n = notice(p)!;
  const key = noticeKey(p);
  const on = noticeStamp(p, s.date);
  const sent = s.decisions[key]?.on === on;
  const text = noticeText(p, n, s.date);
  const limit = p.type === 'CPFF' ? 'money allotted' : 'ceiling';
  return (
    <article className={sent ? 'item decided' : 'item'}>
      <h3>{n.name}<span className="tag">{sent ? 'Sent' : n.dueIn < 0 ? `${days(-n.dueIn)} late` : n.dueIn === 0 ? 'Due today' : `Due in ${days(n.dueIn)}`}</span></h3>
      <p>
        {n.clause} asks for a written notice {n.days} days before {p.type === 'CPFF' ? 'cost' : 'billing'} passes {Math.round(n.share * 100)}% of the {limit}.{' '}
        {n.dueIn < 0 ? `It was due on ${day(addDays(s.date, n.dueIn))}.` : `It is due by ${day(addDays(s.date, n.dueIn))}.`} So far {usd(n.used)} of {usd(n.limit)} is used.{' '}
        {n.runsOutIn > 0 ? `At ${usd(p.burnMonth)} of cost a month the ${limit} runs out on ${day(addDays(s.date, n.runsOutIn))}.` : `The ${limit} is used up.`}{' '}
        After that the customer does not have to pay.
      </p>
      <pre>{text}</pre>
      <div className="row">
        <button onClick={() => copy(text, say, 'Notice copied.')}>Copy notice</button>
        {sent
          ? <button className="quiet" onClick={() => set((x) => { const decisions = { ...x.decisions }; delete decisions[key]; return { ...x, decisions }; })}>Undo</button>
          : <button className="second" onClick={() => set((x) => ({ ...x, decisions: { ...x.decisions, [key]: { kind: 'noticeSent', on } } }))}>Mark as sent</button>}
      </div>
    </article>
  );
}

const FIELDS: [EditField, string][] = [
  ['units', 'Planned'], ['accepted', 'Accepted'], ['inProgress', 'Under way'], ['spent', 'Spent, $'], ['toGo', "Manager's cost to go, $"],
];

function Cell({ p, w, field, label, set }: { p: Program; w: Work; field: EditField; label: string; set: Set }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [err, setErr] = useState('');
  const commit = () => {
    if (draft === null) return;
    const fault = editFault(p, w, field, draft);
    setErr(fault);
    if (fault) return;
    setDraft(null);
    const v = money(draft);
    if (v !== w[field]) {
      set((s) => ({ ...s, programs: s.programs.map((x) => (x.id !== p.id ? x : { ...x, work: x.work.map((y) => (y.id === w.id ? { ...y, [field]: v } : y)) })) }));
    }
  };
  return (
    <td className={field === 'spent' || field === 'toGo' ? 'r money' : 'r count'} data-label={label}>
      <input aria-label={`${label}, ${w.name}`} aria-invalid={!!err} inputMode="decimal" value={draft ?? w[field].toLocaleString('en-US')}
        size={field === 'spent' || field === 'toGo' ? 10 : 5} maxLength={16}
        onChange={(e) => setDraft(e.target.value)} onBlur={commit} onKeyDown={(e) => {
          if (e.key === 'Enter') commit();
          if (e.key === 'Escape') { setDraft(null); setErr(''); }
        }} />
      {err && <small className="err" role="alert">{err}</small>}
    </td>
  );
}

const VERDICT = {
  done: 'Finished', untested: 'Too early to test', supported: 'Record supports it', low: 'Too low', high: 'Too high', unsigned: 'Not signed',
};

export function ProgramView({ s, p, set, say }: Props) {
  const views = [['Manager', managerView(p)], ['Record', recordView(p)], ['Yours', yourView(p, s.decisions)]] as const;
  const n = notice(p);
  const flagged = p.work.filter((w) => ['low', 'high', 'unsigned'].includes(testWork(w).verdict));
  const open = openItems([p], s.decisions, s.date).length;
  const all = openItems(s.programs, s.decisions, s.date);
  const next = all.find((i) => i.program.id !== p.id);
  return (
    <main>
      <p className="crumb"><a href="#/">Back to the division</a></p>
      <h1>{p.name}</h1>
      <p className="lead">{p.manager}. {TYPE_RULE[p.type]}</p>
      <div className="scroll">
        <table className="views">
          <thead><tr><th></th><th className="r">Cost at completion</th><th className="r">Profit at completion</th><th className="r">Profit this quarter</th></tr></thead>
          <tbody>
            {views.map(([name, f]) => (
              <tr key={name} className={name === 'Yours' ? 'yours' : ''}>
                <th>{name}</th><td className="r">{usd(f.estimate)}</td><td className="r"><Amount n={f.profitTotal} /></td>
                <td className="r"><Amount n={f.quarter} />{f.lossBookedNow && <small>whole loss booked now</small>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>{flagged.length || (n && n.state !== 'later') ? 'Decide' : 'Nothing to decide here'}</h2>
      {!flagged.length && <p>No line of this estimate is more than 10% and $50k away from what the record supports.
        {untested(p).length > 0 && ` Too early to test: ${untested(p).join(', ')}.`}</p>}
      {flagged.map((w) => <Item key={w.id} s={s} p={p} w={w} set={set} />)}
      {n && n.state !== 'later' && <NoticeItem s={s} p={p} set={set} say={say} />}
      {open === 0 && (
        <p className="next">{next
          ? <>Nothing is open here. <a href={`#/program/${next.program.id}`}>Next: {next.program.name}</a></>
          : <>Every program is decided. <a href="#/note">Read the forecast note</a></>}</p>
      )}
      <h2>The figures behind it</h2>
      <p>Change a figure, for example after a call with {p.manager}, and all three views follow. A decision made on the old figure opens again. Units under way count as half.</p>
      <p>{basis(p)}</p>
      <div className="scroll">
        <table className="stack figures">
          <thead><tr><th>Work</th>{FIELDS.map(([, l]) => <th key={l} className="r">{l}</th>)}<th className="r">Cost each on record</th><th>Test</th></tr></thead>
          <tbody>
            {p.work.map((w) => {
              const t = testWork(w);
              return (
                <tr key={w.id}>
                  <td className="work">{w.name}</td>
                  {FIELDS.map(([f, l]) => (w.authority === 'unsigned' && !['spent', 'toGo'].includes(f)
                    ? <td key={f} className="r count" data-label={l}>n/a</td> : <Cell key={f} p={p} w={w} field={f} label={l} set={set} />))}
                  <td className="r rate" data-label="Cost each on record">{t.rate && w.authority === 'signed' ? <>{each(t.rate.unitCost)}<small>{t.rate.basis === 'quarter' ? 'this quarter' : 'whole job'}</small></> : w.authority === 'signed' ? 'none yet' : 'n/a'}</td>
                  <td className="verdict" data-label="Test">{VERDICT[t.verdict]}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </main>
  );
}
