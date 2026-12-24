import { useCallback, useEffect, useRef, useState } from 'react';
import { call, Refused } from './api';
import {
  FIELDS, keyChoices, sameKey, setLevel, SEVERITIES, toggleKey, verdict, type Check, type KeyOption, type Missing, type Proof, type Proposal, type Spec,
} from './spec';

interface Exports { first: string; second: string }
interface Handover { spec: string; notes: string }

const NAMES: Record<(typeof FIELDS)[number], string> = {
  title: 'Title', rule: 'Rule', asset: 'Target', severity: 'Severity', path: 'Path', line: 'Line', detail: 'Detail',
};
const POLICY: [Missing, string][] = [
  ['close', 'Close it as fixed'], ['close_if_scanned', 'Close it only if its target was scanned'], ['keep', 'Leave it open'],
];

function save(name: string, body: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([body], { type: 'text/plain' }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function KeyControl({ spec, proof, data, offer, change }: { spec: Spec; proof: Proof; data: Exports; offer: string[] | null; change: (s: Spec) => void }) {
  const [options, setOptions] = useState<KeyOption[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const search = async () => {
    setBusy(true);
    setErr('');
    try { setOptions((await call<{ keys: KeyOption[] }>('/api/keys', { ...data, spec })).keys); } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  return (
    <div className="control">
      <fieldset>
        <legend>The key is made of</legend>
        {keyChoices(proof, spec).map((f) => (
          <label key={f} className="chip"><input type="checkbox" checked={spec.key.includes(f)} onChange={() => change(toggleKey(spec, f))} /> {f}
            {!proof.steady.includes(f) && <em>never comes back</em>}</label>
        ))}
      </fieldset>
      <button className={proof.checks.some((c) => (c.id === 'stable' || c.id === 'unique') && !c.ok) ? '' : 'second'} onClick={search} disabled={busy}>{busy ? 'Trying keys' : 'Find a key that holds'}</button>
      {err && <p className="err" role="alert">{err}</p>}
      {offer && <p className="offer">The model suggests <code>{offer.join(' + ')}</code> {sameKey(offer, spec.key) ? <strong>In use</strong> : <button className="second" onClick={() => change({ ...spec, key: offer })}>Try the model's key</button>}</p>}
      {options && (
        <ul className="options">
          {options.map((o) => (
            <li key={o.key.join()}>
              <code>{o.key.join(' + ')}</code>
              <span>{!o.lost && !o.moved ? 'Holds in both runs' : `${o.moved} get a new key, ${o.lost} vanish`}</span>
              {sameKey(o.key, spec.key) ? <strong>In use</strong> : <button className="second" onClick={() => change({ ...spec, key: o.key })}>Use this key</button>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Control({ c, spec, proof, data, offer, change }: { c: Check; spec: Spec; proof: Proof; data: Exports; offer: string[] | null; change: (s: Spec) => void }) {
  if (c.id === 'stable') return <KeyControl {...{ spec, proof, data, offer, change }} />;
  if (c.id === 'closing') {
    return (
      <div className="control">
        <fieldset><legend>When a finding is missing from an export</legend>
          {POLICY.map(([v, l]) => <label key={v} className="radio"><input type="radio" name="missing" checked={spec.missing === v} onChange={() => change({ ...spec, missing: v })} /> {l}</label>)}
        </fieldset>
      </div>
    );
  }
  if (c.id === 'severity') {
    return (
      <div className="control levels">
        {c.values!.slice(0, 30).map((v) => (
          <label key={v.value} className={v.to ? '' : 'todo'}><span><code>{v.value || '(empty)'}</code> {v.count} rows</span>
            <select value={v.to ?? ''} disabled={!v.value} onChange={(e) => change(setLevel(spec, v.value, e.target.value))}>
              <option value="">not translated</option>{SEVERITIES.map((x) => <option key={x}>{x}</option>)}
            </select></label>
        ))}
      </div>
    );
  }
  if (c.id === 'secrets') {
    return <div className="control"><label className="radio"><input type="checkbox" checked={spec.mask_secrets} onChange={(e) => change({ ...spec, mask_secrets: e.target.checked })} /> Mask secrets before a ticket is written</label></div>;
  }
  if (c.id === 'lands') {
    return (
      <div className="control levels">
        {FIELDS.map((f) => (
          <label key={f}><span>{NAMES[f]}</span>
            <select value={spec.fields[f] ?? ''} onChange={(e) => change({ ...spec, fields: { ...spec.fields, [f]: e.target.value || null } })}>
              <option value="">not mapped</option>{proof.fields.map((x) => <option key={x}>{x}</option>)}
            </select></label>
        ))}
      </div>
    );
  }
  return <p className="hint">Change the key in the check above.</p>;
}

function Own({ data, onTry }: { data: Exports; onTry: (d: Exports) => Promise<string> }) {
  const [v, setV] = useState(data);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const box = (k: keyof Exports, label: string) => (
    <div>
      <label>{label}<textarea rows={9} wrap="off" spellCheck={false} value={v[k]} onChange={(e) => setV({ ...v, [k]: e.target.value })} /></label>
      <label className="file">Choose file<input type="file" accept=".json,.csv,.sarif,application/json,text/csv" onChange={async (e) => {
        const f = e.target.files?.[0];
        e.target.value = '';
        if (!f) return;
        if (f.size > 3_000_000) return setErr(`${f.name.slice(0, 40)} is larger than 3 MB. Cut both exports down to the same few targets.`);
        setErr('');
        const body = await f.text();
        setV((x) => ({ ...x, [k]: body }));
      }} /></label>
    </div>
  );
  return (
    <details>
      <summary>Use your own exports</summary>
      <p>Two runs of the same scanner, in JSON, SARIF or CSV. They go to this server for the check and are not stored. Take out customer names first if you are not allowed to share them.</p>
      <div className="two">{box('first', 'First run')}{box('second', 'Next run')}</div>
      <button disabled={busy} onClick={async () => { setBusy(true); setErr(await onTry(v)); setBusy(false); }}>{busy ? 'Checking' : 'Prove these exports'}</button>
      {err && <p className="err" role="alert">{err} The case above is unchanged.</p>}
    </details>
  );
}

export function App() {
  const [data, setData] = useState<Exports | null>(null);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [spec, setSpec] = useState<Spec | null>(null);
  const [proof, setProof] = useState<Proof | null>(null);
  const [hand, setHand] = useState<Handover | null>(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [round, setRound] = useState(0);
  const [said, say] = useState('');
  const turn = useRef(0);
  const opened = useRef(0);

  // Answers can overtake each other; only the one to the latest change may be shown.
  const run = useCallback(async (d: Exports, s: Spec) => {
    const mine = ++turn.current;
    setBusy(true);
    setHand(null);
    try {
      const p = await call<Proof>('/api/prove', { ...d, spec: s });
      const h = p.ok ? await call<Handover>('/api/handover', { ...d, spec: s }) : null;
      if (mine !== turn.current) return;
      setProof(p);
      setHand(h);
      setErr('');
    } catch (e) {
      if (mine === turn.current) setErr((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  }, []);

  const open = useCallback(async (d: Exports): Promise<string> => {
    const mine = ++opened.current;
    try {
      const p = await call<Proposal>('/api/propose', { first: d.first });
      const r = await call<Proof>('/api/prove', { ...d, spec: p.spec });
      const h = r.ok ? await call<Handover>('/api/handover', { ...d, spec: p.spec }) : null;
      if (mine !== opened.current) return '';
      // From here on an answer to an earlier change belongs to the case that was left.
      turn.current++;
      setData(d); setProposal(p); setSpec(p.spec); setProof(r); setHand(h); setErr(''); setBusy(false);
      setRound((x) => x + 1);
      window.scrollTo(0, 0);
      return '';
    } catch (e) {
      return e instanceof Refused ? e.message : 'Something went wrong. Try again.';
    }
  }, []);

  const sample = useCallback(async (): Promise<boolean> => {
    let bad: string;
    try { bad = await open(await call<Exports>('/api/sample')); } catch (e) { bad = (e as Error).message; }
    setErr(bad);
    return !bad;
  }, [open]);
  useEffect(() => { void sample(); }, [sample]);
  useEffect(() => { if (!said) return; const t = setTimeout(() => say(''), 5000); return () => clearTimeout(t); }, [said]);

  const change = (s: Spec) => { setSpec(s); void run(data!, s); };
  const copy = async (t: string) => {
    try { await navigator.clipboard.writeText(t); say('Handover note copied.'); } catch { say('This browser does not allow copying. Select the text and copy it by hand.'); }
  };
  const r = proof?.replay;
  return (
    <>
      <header><div className="bar"><strong>Scanner connector proof desk</strong>
        <button className="quiet" onClick={async () => { if (await sample()) say('The sample exports are back.'); }}>Reset sample data</button></div></header>
      <main>
        <h1>Will your custom connector survive the second scan?</h1>
        <p className="lead">For the engineer who connects a customer's own scanner to the ticket platform. The first import usually looks fine. This desk replays two scans in a row and shows what would go wrong before the customer sees it.</p>
        {err && <div className="err box" role="alert"><p>{err}</p><button onClick={() => (data && spec ? run(data, spec) : sample())}>Try again</button></div>}
        {!proof && !err && <p>Replaying the sample exports.</p>}
        {proof && spec && data && proposal && r && (
          <>
            <section className={`verdict ${proof.ok ? 'pass' : 'fail'}`} aria-live="polite" aria-busy={busy}>
              <h2>{proof.ok ? 'Safe to hand over: all 6 checks pass' : `Do not switch it on: ${proof.failed} of 6 checks fail`}</h2>
              <p>{verdict(proof)}</p>
              <button className="next" onClick={() => document.getElementById(proof.ok ? 'handover' : `check-${proof.checks.find((c) => !c.ok)!.id}`)?.scrollIntoView({ behavior: 'smooth' })}>
                {proof.ok ? 'Go to the handover' : 'Go to the first failing check'}</button>
              <dl>
                <div><dt>Run 1</dt><dd>{r.first_open} tickets opened</dd></div>
                <div><dt>Run 2, opened</dt><dd>{r.open}{r.duplicates > 0 && <b>, {r.duplicates} of them duplicates</b>}</dd></div>
                <div><dt>Run 2, closed</dt><dd>{r.close}{r.wrong > 0 && <b>, {r.wrong} of them wrongly</b>}</dd></div>
                <div><dt>Run 2, held or left open</dt><dd>{r.held} held, {r.left_open} left open</dd></div>
              </dl>
              {proof.not_judged > 0 && <p>{proof.not_judged} findings sit in groups too large to compare one by one, so duplicates among them are not counted.</p>}
            </section>
            <p className="by"><strong>{proposal.by === 'model' ? 'Proposed by a model' : 'Proposed by rules, no model'}.</strong> {proposal.note} Either way the checks below are code.
              {proposal.reason && ` Its reason: "${proposal.reason}"`}{proposal.refused.length > 0 && ` Refused from its answer: ${proposal.refused.slice(0, 4).join('; ')}.`}</p>
            <ol className="checks">
              {proof.checks.map((c) => (
                <li key={c.id} id={`check-${c.id}`} className={c.ok ? 'ok' : 'bad'}>
                  <div className="what">
                    <h3><span className="mark">{c.ok ? 'Pass' : 'Fail'}</span> {c.title}</h3>
                    <p>{c.says}</p>
                    {c.examples.length > 0 && <ul>{c.examples.map((x, i) => <li key={i}>{x}</li>)}</ul>}
                  </div>
                  <Control key={round} {...{ c, spec, proof, data, change }} offer={proposal.model_key} />
                </li>
              ))}
            </ol>
            <section id="handover">
              <h2>Hand it over</h2>
              {hand ? (
                <>
                  <p>The file you save is the same code that ran the replay above. It needs Python and nothing else.</p>
                  <pre>{hand.notes}</pre>
                  <div className="row">
                    <a className="btn" href="/api/connector" download="connector.py">Save connector.py</a>
                    <button className="second" onClick={() => save('spec.json', hand.spec)}>Save spec.json</button>
                    <button className="second" onClick={() => copy(hand.notes)}>Copy handover note</button>
                  </div>
                </>
              ) : <p>The connector file, its spec and the note for support appear here once all checks pass.</p>}
            </section>
            <details>
              <summary>What a model is shown</summary>
              <p>Field names, how many different values each has, and the shape of one value. Letters become a, digits become 9. Only short severity values are shown as they are.</p>
              <div className="scroll"><table><thead><tr><th>Field</th><th className="r">Different values</th><th>Shape of one value</th></tr></thead>
                <tbody>{proposal.outline.fields.map((f) => <tr key={f.field}><td><code>{f.field}</code></td><td className="r">{f.different_values}</td><td><code>{f.example_shape}</code></td></tr>)}</tbody></table></div>
              <p>Severity values: {proposal.outline.severity_values.join(', ') || 'held back'}</p>
            </details>
            <Own key={round} data={data} onTry={open} />
          </>
        )}
      </main>
      <footer>The sample scanner, its findings and its repositories are invented. No ticket system is connected.</footer>
      <div role="status" className={said ? 'toast on' : 'toast'}>{said}</div>
    </>
  );
}
