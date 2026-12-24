import { useEffect, useMemo, useRef, useState } from 'react';
import {
  dataKinds, find, MIN_TEXT, NO_ANSWERS, openCase, peopleCsv, record, SAMPLE, when, type Answers, type Case, type Findings, type Input,
} from './caseFile';
import { DATA_WORDS, utc } from './log';
import { stampTime, type Duty } from './scope';

const sampleCase = (): Case => { const r = openCase(SAMPLE, true); if (!r.ok) throw new Error(r.errors.join(' ')); return r.value; };
const n = (x: number) => x.toLocaleString('en-US');
const ROWS = 200;

function save(name: string, body: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([body], { type: 'text/csv' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function DutyTable({ duties, only }: { duties: Duty[]; only?: Set<string> }) {
  return (
    <div className="scroll">
      <table className="stack">
        <thead><tr><th>Latest</th><th>Who is told</th><th className="r">People</th><th>Rule</th></tr></thead>
        <tbody>
          {duties.map((d) => (
            <tr key={d.who} className={only?.has(d.who) ? 'extra' : ''}>
              <td className="date">{when(d.due)}</td>
              <td><strong>{d.who}</strong><small>{d.detail}</small></td>
              <td className="r" data-label="people">{n(d.people)}</td>
              <td className="rule">{d.rule}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function activity(g: Findings['groups'][number]): string {
  const c = { signin: 0, bind: 0, sync: 0, rule: 0 };
  let throttled = false;
  const ids = new Set<string>();
  for (const e of g.events) {
    if (e.kind in c) c[e.kind as keyof typeof c]++;
    if (e.kind === 'bind') e.ids.forEach((i) => ids.add(i));
    if ((e.kind === 'bind' || e.kind === 'sync') && e.throttled) throttled = true;
  }
  const many = (k: number, one: string, more: string) => (k ? [`${n(k)} ${k === 1 ? one : more}`] : []);
  return [
    ...many(c.signin, 'sign-in', 'sign-ins'), ...many(ids.size, 'message opened', 'messages opened'), ...many(c.sync, 'folder copied', 'folders copied'),
    ...many(c.rule, 'forwarding rule set', 'forwarding rules set'), ...(throttled ? ['logging throttled'] : []),
  ].join(', ') || 'other activity only';
}

function Doubtful({ f, set }: { f: Findings; set: (u: (a: Answers) => Answers) => void }) {
  const [form, setForm] = useState(false);
  const [who, setWho] = useState('');
  const [done, setDone] = useState('');
  const [err, setErr] = useState('');
  const seen = new Set(f.dutiesProven.map((d) => d.who));
  const added = f.dutiesAll.filter((d) => !seen.has(d.who));
  const gone = f.dutiesProven.filter((d) => !f.dutiesAll.some((x) => x.who === d.who));
  if (!f.groups.some((g) => g.mark === 'attacker')) return <p>Mark the intruder's sessions first.</p>;
  if (!f.unsure.length && !f.more.length) return <p>No mail is in doubt: the log was not throttled, has no gap at either end, and each rule can be read.</p>;
  return (
    <>
      {f.scope.doubts.map((d) => <p key={d}>{d}</p>)}
      <p>
        {f.unsure.length > 0 && <>That leaves <strong>{n(f.unsure.length)} {f.unsure.length === 1 ? 'person' : 'people'}</strong> with no proof either way. </>}
        {f.more.length > 0 && <>{n(f.more.length)} already proven may have lost more kinds of data. </>}HIPAA presumes a breach unless you can show a low
        probability that the data was compromised.
      </p>
      {(added.length > 0 || gone.length > 0) && (
        <p className="effect">Counting them {added.length > 0 && <>adds {added.map((d) => `${d.who} (${when(d.due)})`).join(', ')}</>}{added.length > 0 && gone.length > 0 && ' and '}{gone.length > 0 && <>replaces {gone.map((d) => d.who).join(', ')}</>}.</p>
      )}
      {f.doubt ? (
        <div className="row">
          <p className="said">{f.doubt.kind === 'count' ? 'You count them.' : 'You leave them out as low probability. Your four factors are in the record.'}</p>
          <button className="quiet" onClick={() => set((a) => ({ ...a, doubt: null }))}>Undo</button>
        </div>
      ) : form ? (
        <form onSubmit={(e) => {
          e.preventDefault();
          if (who.trim().length < MIN_TEXT || done.trim().length < MIN_TEXT) return setErr(`Answer both, in at least ${MIN_TEXT} characters each. An auditor will read them.`);
          setErr('');
          setForm(false);
          set((a) => ({ ...a, doubt: { kind: 'low', who: who.trim(), done: done.trim(), on: f.doubtOn } }));
        }}>
          <ol className="factors">
            <li><strong>What data?</strong> {dataKinds([...f.unsure, ...f.more]).join(', ')}.</li>
            <li><label><strong>Who had access?</strong> An unknown intruder is hard to call low risk.
              <input value={who} maxLength={300} onChange={(e) => setWho(e.target.value)} /></label></li>
            <li><strong>Was it acquired or viewed?</strong> No record of it, but the log is incomplete.</li>
            <li><label><strong>What reduced the risk?</strong> For example a second log that covers the gap.
              <input value={done} maxLength={300} onChange={(e) => setDone(e.target.value)} /></label></li>
          </ol>
          <div className="row"><button type="submit">Save assessment</button><button type="button" className="quiet" onClick={() => { setForm(false); setErr(''); }}>Cancel</button></div>
          {err && <p className="err" role="alert">{err}</p>}
        </form>
      ) : (
        <div className="row">
          <button onClick={() => set((a) => ({ ...a, doubt: { kind: 'count', on: f.doubtOn } }))}>Count them</button>
          <button className="second" onClick={() => setForm(true)}>Argue low probability</button>
        </div>
      )}
    </>
  );
}

function Missing({ f, set }: { f: Findings; set: (u: (a: Answers) => Answers) => void }) {
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  return (
    <div className="missing">
      <p><strong>{n(f.scope.missing.length)} opened {f.scope.missing.length === 1 ? 'message is' : 'messages are'} not in the mail list.</strong> It may have been deleted by the intruder. Recover it and add it to the list, or write what it held.</p>
      <ul>{f.scope.missing.slice(0, 5).map((m) => <li key={m}><code>{m}</code></li>)}{f.scope.missing.length > 5 && <li>and {n(f.scope.missing.length - 5)} more</li>}</ul>
      {f.missing ? <div className="row"><p className="said">{f.missing.note}</p><button className="quiet" onClick={() => set((a) => ({ ...a, missing: null }))}>Undo</button></div> : (
        <form onSubmit={(e) => {
          e.preventDefault();
          if (note.trim().length < MIN_TEXT) return setErr(`Write at least ${MIN_TEXT} characters.`);
          setErr('');
          set((a) => ({ ...a, missing: { note: note.trim(), on: f.missingOn } }));
        }}>
          <label>What did it hold, and how do you know?<input value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} /></label>
          <div className="row"><button type="submit">Save note</button></div>
          {err && <p className="err" role="alert">{err}</p>}
        </form>
      )}
    </div>
  );
}

function Files({ input, onOpen }: { input: Input; onOpen: (c: Case) => void }) {
  const [v, setV] = useState<Input>(input);
  const [errors, setErrors] = useState<string[]>([]);
  const [names, setNames] = useState<Partial<Record<keyof Input, string>>>({});
  const box = (k: 'log' | 'mail', label: string) => (
    <div className="file-box">
      <h3>{label}</h3>
      <div className="row">
        <label className="file">Choose file<input type="file" accept=".csv,text/csv" onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = '';
          if (!file) return;
          if (file.size > 60_000_000) return setErrors([`${file.name.slice(0, 40)} is larger than 60 MB. Export a shorter period.`]);
          const body = await file.text();
          setV((x) => ({ ...x, [k]: body }));
          setNames((x) => ({ ...x, [k]: file.name.slice(0, 60) }));
          setErrors([]);
        }} /></label>
        <button type="button" className="quiet" onClick={() => save(k === 'log' ? 'sample-audit-log.csv' : 'sample-mail-list.csv', SAMPLE[k])}>Save the sample as a pattern</button>
      </div>
      {v[k].length > 200_000
        ? <p>{names[k]}: {n(Math.round(v[k].length / 1000))} KB, read in this browser.</p>
        : <label>{names[k] ? `From ${names[k]}` : 'Or paste it here'}<textarea rows={7} wrap="off" spellCheck={false} value={v[k]} onChange={(e) => setV({ ...v, [k]: e.target.value })} /></label>}
    </div>
  );
  return (
    <details id="files">
      <summary>Use your own export</summary>
      <p>Your files are read in this browser. The page is served with a rule that makes the browser refuse to upload them. Closing or reloading the tab forgets the files.</p>
      {box('log', 'Audit log from Purview (.csv with the AuditData column)')}
      {box('mail', 'Mail list: which message holds whose data')}
      <p>One row for each message, from your content search. <code>people</code> takes record numbers or ranges such as <code>H1001..H1180</code>. <code>held_for</code> is empty for your own patients and names the health plan otherwise. <code>locked</code> is yes for an encrypted file, and <code>password_in</code> is the message that carries its password. <code>data</code> takes these words: {DATA_WORDS.join(', ')}.</p>
      <label>Contract hours for each plan<textarea rows={3} value={v.contracts} onChange={(e) => setV({ ...v, contracts: e.target.value })} /></label>
      <div className="row dates">
        <label>Phishing mail came, UTC<input type="datetime-local" value={v.since} onChange={(e) => setV({ ...v, since: e.target.value })} /></label>
        <label>Discovered, local time<input type="datetime-local" value={v.discovered} onChange={(e) => setV({ ...v, discovered: e.target.value })} /></label>
      </div>
      <p>Discovery is the first day anyone on the staff knew, or would have known with reasonable care.</p>
      <div className="row"><button onClick={() => {
        const r = openCase(v);
        setErrors(r.ok ? [] : r.errors);
        if (r.ok) onOpen(r.value);
      }}>Work out this case</button></div>
      {errors.length > 0 && <div className="err" role="alert"><p>Nothing was loaded. The case above is unchanged.</p><ul>{errors.slice(0, 10).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 10 && <p>And {errors.length - 10} more.</p>}</div>}
    </details>
  );
}

export function App() {
  const [c, setCase] = useState(sampleCase);
  const [a, set] = useState<Answers>(NO_ANSWERS);
  const [round, setRound] = useState(0);
  const [said, say] = useState('');
  const top = useRef<HTMLHeadingElement>(null);
  const f = useMemo(() => find(c, a), [c, a]);
  useEffect(() => { if (!said) return; const t = setTimeout(() => say(''), 5000); return () => clearTimeout(t); }, [said]);
  useEffect(() => {
    if (c.sample) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener('beforeunload', warn);
    return () => removeEventListener('beforeunload', warn);
  }, [c.sample]);
  const start = (next: Case, msg: string) => { setCase(next); set(NO_ANSWERS); setRound((x) => x + 1); say(msg); top.current?.scrollIntoView(); };
  const user = c.log.find((e) => e.user)?.user ?? 'this user';
  const text = record(c, f);
  const next = f.duties[0];
  const withData = f.scope.verdicts.filter((v) => v.mail.people.length || v.level !== 'none').sort((x, y) => 'proven unsure none'.indexOf(x.level) - 'proven unsure none'.indexOf(y.level));
  const copy = async () => {
    try { await navigator.clipboard.writeText(text ?? ''); say('Decision record copied.'); } catch { say('This browser does not allow copying. Select the text and copy it by hand.'); }
  };
  return (
    <>
      <header><div className="bar"><strong>Mailbox breach scope desk</strong><span>{c.sample ? 'Sample case, all data invented' : 'Your case, in this browser only'}</span>
        <button className="quiet" onClick={() => { if (c.sample || confirm('Leave your case? Its files and answers are forgotten.')) start(sampleCase(), 'The sample case is back.'); }}>{c.sample ? 'Reset sample data' : 'Back to the sample'}</button></div></header>
      <div className="strip" aria-live="polite"><div>
        <span><b>{n(f.proven.length)}</b> people proven</span>
        <span><b>{n(f.unsure.length)}</b> not ruled out{f.doubt ? (f.doubt.kind === 'count' ? ', counted' : ', left out') : ''}</span>
        <span>{next ? <>First deadline <b>{when(next.due)}</b></> : 'No deadline yet'}</span>
      </div></div>
      <main key={round}>
        <h1 ref={top}>One mailbox was broken into. Whose data was in reach, and who must be told by when?</h1>
        <p className="lead">
          For the person who answers for IT security at a healthcare provider. It reads the Microsoft 365 audit log of <strong>{user}</strong>, matches
          it with the patients named in each message, and works out the HIPAA, state and contract deadlines.
        </p>
        <p className="row go">
          <a className="button" href={f.open.length ? '#doubt' : '#record'}>{f.open.length ? 'Decide what is still open' : 'Read the record'}</a>
          <a className="button second" href="#files" onClick={() => { const d = document.getElementById('files') as HTMLDetailsElement | null; if (d) d.open = true; }}>Use your own export</a>
        </p>
        {c.notes.map((x) => <p key={x} className="note">{x}</p>)}

        <section>
          <h2>Who must be told</h2>
          {f.duties.length ? <DutyTable duties={f.duties} only={f.doubt?.kind === 'count' ? new Set(f.dutiesAll.map((d) => d.who).filter((w) => !f.dutiesProven.some((d) => d.who === w))) : undefined} />
            : <p>{f.groups.some((g) => g.mark === 'attacker') ? 'Nobody so far. No message with personal data was reached.' : 'No session is marked as the intruder, so there is nothing to work out.'}</p>}
          <p className="under">Counted from discovery on {when(c.discovered)}. {f.open.length > 0
            ? <>Not final: {f.open.join(' ')} <a href="#doubt">Decide below</a></>
            : <>Every question is answered. <a href="#record">Read the record</a></>}</p>
        </section>

        <section>
          <h2>1. Which sessions were the intruder's?</h2>
          <p>Suggested from what was normal before the phishing mail of {stampTime(utc(c.since))}. Change a tick if you know better, and all counts follow.</p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Intruder</th><th>Address and session</th><th>What it did</th><th>Why it is marked so</th></tr></thead>
              <tbody>
                {f.groups.map((g) => (
                  <tr key={g.key} className={g.mark === 'attacker' ? 'bad' : ''}>
                    <td data-label="intruder"><input type="checkbox" aria-label={`Intruder: ${g.ip}, session ${g.session || 'none'}`} checked={g.mark === 'attacker'}
                      onChange={(e) => { const mark = e.target.checked ? 'attacker' as const : 'user' as const; set((x) => ({ ...x, marks: { ...x.marks, [g.key]: mark } })); }} /></td>
                    <td className="ip">{g.ip}<small>{g.session || 'no session'}</small><small>{stampTime(g.first)}</small></td>
                    <td>{activity(g)}{g.client && <small>{g.client.slice(0, 60)}</small>}</td>
                    <td className="because">{g.mark !== g.suggest && <strong>You changed this. </strong>}{g.because}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {f.outside.length > 0 && <p className="note">The marked sessions also did this, and this desk does not judge it: {f.outside.slice(0, 12).join(', ')}. Check it by hand.</p>}

        <section>
          <h2>2. What could they reach?</h2>
          <p>An opened message is proof for that message. A copied folder is proof for all mail in it at that time, and leaves the rest of the mailbox in doubt. A locked file counts only if its password was in reach too.</p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Message</th><th className="r">People</th><th>Result</th><th>Evidence</th></tr></thead>
              <tbody>
                {withData.slice(0, ROWS).map((v) => (
                  <tr key={v.mail.id}>
                    <td className="msg">{v.mail.subject || '(no subject)'}<small>{v.mail.folder}{v.mail.heldFor && `, held for ${v.mail.heldFor}`}</small></td>
                    <td className="r" data-label="people named">{n(v.mail.people.length)}</td>
                    <td><span className={`tag ${v.level}`}>{v.level === 'proven' ? 'Reached' : v.level === 'unsure' ? 'Not ruled out' : v.saved ? 'Locked, left out' : 'Not reached'}</span></td>
                    <td className="because">{v.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {withData.length > ROWS && <p>The first {ROWS} of {n(withData.length)} messages are shown. All are counted.</p>}
        </section>

        <section id="doubt">
          <h2>3. What the log cannot show</h2>
          {f.scope.missing.length > 0 && <Missing f={f} set={set} />}
          <Doubtful f={f} set={set} />
        </section>

        <section id="record">
          <h2>4. The record</h2>
          {text ? (
            <>
              <pre>{text}</pre>
              <div className="row"><button onClick={copy}>Copy record</button>
                <button className="second" onClick={() => save('people-to-notify.csv', peopleCsv(f.counted))}>Save list of {n(f.counted.length)} people</button></div>
            </>
          ) : <ul>{f.open.map((o) => <li key={o}>Still open: {o}</li>)}</ul>}
        </section>
        <Files input={c.input} onOpen={(x) => start(x, 'Your case is worked out.')} />
      </main>
      <footer>Rules checked in December 2026. Not covered: files in SharePoint or OneDrive, other states, clinic licensing rules and delays asked for by the police. Your counsel has the last word.</footer>
      <div role="status" className={said ? 'toast on' : 'toast'}>{said}</div>
    </>
  );
}
