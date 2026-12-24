import { useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { diffLines, shorten } from './diff';

type Fields = Record<string, any>;
interface Sent { key: string; tool: string; input: Fields; calls: number }
interface Run { id: string; version: number; status: string; error: string | null; event: Fields; step: string | null; question: Fields | null; waited: number | null; cost: number; sent: Sent[] }
interface Draft { id: string; title: string; why: string; source: string }
interface Workflow { name: string; version: number; source: string; trigger: { source: string; event: string; when: Fields; key: string }; drafts: Draft[]; runs: Run[] }
interface State { model: boolean; workflows: Workflow[] }
interface Plan { run: string; verdict: 'moves' | 'asks_again' | 'stays'; reasons: string[]; backTo?: string; rerunCost: number }
interface Tally { repeated: number; repeatedUsd: number; unapproved: number; skipped: number; asked: number; old: number }
interface Check { version: number; token: string; plans: Plan[]; options: Record<'restart' | 'carryOn' | 'leave' | 'check', Tally> }
interface Card { id: number; step: string; question: Fields; version: number; status: string; waited: number }
interface Detail extends Run { workflow: string; cards: Card[]; trace: Fields[] }
interface Notice { tone: string; text: string; problems?: string[]; run?: string }

const VERDICT = { moves: 'Moves', asks_again: 'Asks again', stays: 'Stays' };
const STATUS: Record<string, string> = { queued: 'Moving', running: 'Moving', waiting: 'Waiting', done: 'Finished', declined: 'Declined', failed: 'Failed' };

const store = {
  get(k: string) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k: string, v: string) { try { localStorage.setItem(k, v); } catch { /* private window: the page still works until it is closed */ } },
  del(k: string) { try { localStorage.removeItem(k); } catch { /* as above */ } },
};
const workspace = store.get('workspace') ?? Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
store.set('workspace', workspace);

class Refused extends Error { constructor(message: string, public problems: string[] = []) { super(message); } }
async function api<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { method: body === undefined ? 'GET' : 'POST', signal: AbortSignal.timeout(30000), headers: { 'x-workspace': workspace, 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch { throw new Refused('The server did not answer. Try again in a moment.'); }
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Refused(data?.message ?? 'The server is starting. Try again in a moment.', data?.problems);
  return data;
}
const failed = (e: unknown): Notice => ({ tone: 'bad', text: e instanceof Error ? e.message : 'Something went wrong.', problems: e instanceof Refused ? e.problems : [] });

const value = (k: string, v: unknown) => k === 'amount' ? `$${Number(v).toFixed(2)}` : typeof v === 'object' ? JSON.stringify(v) : String(v);
const call = (tool: string, input: Fields) => <><code>{tool}</code> {Object.entries(input).map(([k, v]) => value(k, v)).join(' · ')}</>;
const ago = (s: number) => s < 90 ? 'just now' : s < 5400 ? `${Math.round(s / 60)} min` : `${Math.round(s / 3600)} h`;
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const cost = (n: number) => `$${n.toFixed(4)}`;

function Box({ notice, open }: { notice: Notice; open?: (run: string) => void }) {
  return (
    <div className={`box ${notice.tone}`} role="status">
      {notice.text} {notice.run && open && <button className="link" onClick={() => open(notice.run!)}>Open {notice.run}</button>}
      {!!notice.problems?.length && <ul>{notice.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
    </div>
  );
}

function App() {
  const [state, setState] = useState<State>();
  const [name, setName] = useState('refund-request');
  const [sources, setSources] = useState<Record<string, string>>({});
  const [edit, setEdit] = useState(false);
  const [check, setCheck] = useState<Check>();
  const [keep, setKeep] = useState<string[]>([]);
  const [notice, setNotice] = useState<Notice>();
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const round = useRef(0);
  const results = useRef<HTMLElement>(null);
  useEffect(() => { if (check && innerWidth <= 900) results.current?.scrollIntoView({ behavior: 'smooth' }); }, [check]);

  const load = useCallback(async () => {
    const mine = ++round.current;
    const s = await api<State>('/api/state');
    if (mine === round.current) { setState(s); setTick((t) => t + 1); }
  }, []);
  const first = useCallback(() => load().catch((e) => setNotice(failed(e))), [load]);
  useEffect(() => { void first(); }, [first]);
  useEffect(() => {
    const read = () => setOpen(/^#run=([\w-]+)$/.exec(location.hash)?.[1] ?? null);
    read();
    addEventListener('hashchange', read);
    return () => removeEventListener('hashchange', read);
  }, []);

  const moving = state?.workflows.some((w) => w.runs.some((r) => r.status === 'queued' || r.status === 'running'));
  useEffect(() => {
    if (!moving) return;
    const t = setTimeout(() => { load().catch(() => setTick((x) => x + 1)); }, 400);
    return () => clearTimeout(t);
  }, [moving, tick, load]);

  if (!state) {
    return <main><h1>Deploy check for parked agent runs</h1>{notice ? <><Box notice={notice} /><button className="main" onClick={() => { setNotice(undefined); void first(); }}>Try again</button></> : <p className="soft">Loading the sample runs.</p>}</main>;
  }
  const flow = state.workflows.find((w) => w.name === name) ?? state.workflows[0];
  const source = sources[flow.name] ?? store.get(`draft:${flow.name}`) ?? flow.drafts[0].source;
  const draft = flow.drafts.find((d) => d.source === source);
  const parked = flow.runs.filter((r) => r.status === 'waiting');
  const rest = flow.runs.filter((r) => r.status !== 'waiting');
  const nothing = source.trim() === flow.source.trim();

  const change = (text: string) => { setSources({ ...sources, [flow.name]: text }); store.set(`draft:${flow.name}`, text); setCheck(undefined); setNotice(undefined); };
  const act = async (f: () => Promise<Notice | undefined | void>) => {
    if (busy) return;
    setBusy(true);
    try { setNotice((await f()) ?? undefined); } catch (e) { setNotice(failed(e)); } finally { setBusy(false); }
  };
  const runCheck = () => act(async () => { setKeep([]); setCheck(undefined); setCheck(await api<Check>(`/api/workflows/${flow.name}/check`, { source })); });
  const deploy = () => act(async () => {
    try {
      const d = await api<{ version: number; moves: number; asks_again: number; stays: number }>(`/api/workflows/${flow.name}/deploy`, { source, token: check!.token, keep });
      const next = check!.plans.find((p) => p.verdict === 'asks_again' && !keep.includes(p.run) && !p.reasons[0].includes('has not run here'))
        ?? check!.plans.find((p) => p.verdict === 'asks_again' && !keep.includes(p.run)) ?? check!.plans[0];
      return { tone: 'good', text: `Version ${d.version} is live. ${d.moves} moved, ${d.asks_again} ${d.asks_again === 1 ? 'was' : 'were'} asked again, ${d.stays} ${d.stays === 1 ? 'finishes' : 'finish'} on the old version.`, run: next?.run };
    } finally { setCheck(undefined); await load(); }
  });
  const reset = () => act(async () => {
    await api('/api/reset', {});
    for (const w of state.workflows) store.del(`draft:${w.name}`);
    setSources({}); setCheck(undefined); setEdit(false); location.hash = '';
    await load();
    return { tone: 'good', text: 'The sample data is back as it was.' };
  });
  const show = (id: string) => { location.hash = `run=${id}`; };
  const pick = (n: string) => { setName(n); setCheck(undefined); setNotice(undefined); setEdit(false); };
  const counts = check && { moves: 0, asks_again: 0, stays: 0 };
  if (check && counts) for (const p of check.plans) counts[keep.includes(p.run) ? 'stays' : p.verdict] += 1;
  const paid = check ? check.plans.filter((p) => !keep.includes(p.run)).reduce((n, p) => n + p.rerunCost, 0) : 0;

  return (
    <>
      <header>
        <b>Deploy check for parked runs</b>
        <nav className="tabs" aria-label="Workflows">
          {state.workflows.map((w) => <button key={w.name} className={w === flow ? 'on' : ''} aria-pressed={w === flow} onClick={() => pick(w.name)}>{w.name}</button>)}
        </nav>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      <main>
        <h1>{parked.length ? `${plural(parked.length, 'agent run')} of ${flow.name} ${parked.length === 1 ? 'waits' : 'wait'} for a person. What happens to them if you ship this change?` : `No run of ${flow.name} waits for a person. A change can go live freely.`}</h1>
        <p className="lead">A run can wait hours for an approval. If the workflow changes meanwhile, it may pay an amount nobody approved or repeat a step. This check replays each parked run against your change before you deploy.</p>
        {notice && <Box notice={notice} open={show} />}
        <div className="cols">
          <section>
            <h2>1. The change to version {flow.version}</h2>
            <label>Sample change
              <select value={draft?.id ?? ''} onChange={(e) => change(flow.drafts.find((d) => d.id === e.target.value)?.source ?? source)}>
                {!draft && <option value="">Your own edit</option>}
                {flow.drafts.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
              </select>
            </label>
            {draft && <p className="small soft">{draft.why}</p>}
            <p><button className="main" onClick={runCheck} disabled={busy || nothing}>Check parked runs</button></p>
            <div className="row">
              <button className={edit ? '' : 'on'} aria-pressed={!edit} onClick={() => setEdit(false)}>What changes</button>
              <button className={edit ? 'on' : ''} aria-pressed={edit} onClick={() => setEdit(true)}>Edit the workflow</button>
              {nothing || <button className="link" onClick={() => change(flow.source)}>Back to version {flow.version}</button>}
            </div>
            {edit
              ? <textarea aria-label="Workflow in YAML" className="mono" style={{ marginTop: 8, marginBottom: 12 }} rows={24} wrap="off" spellCheck={false} value={source} onChange={(e) => change(e.target.value)} />
              : nothing
                ? <p className="box info" style={{ marginTop: 10 }}>This is version {flow.version}, which is live. Pick a sample change or press Edit the workflow.</p>
                : <div className="diff mono">{shorten(diffLines(flow.source, source)).map((l, i) => <div key={i} className={l.kind}>{l.kind === 'add' ? '+ ' : l.kind === 'del' ? '- ' : l.kind === 'gap' ? '' : '  '}{l.text || ' '}</div>)}</div>}
          </section>

          <section ref={results}>
            <h2>2. Parked runs</h2>
            {parked.length === 0 && <p className="soft">Nobody is being waited for. Start a run with an event below.</p>}
            {parked.length > 0 && (
              <div className="scroll"><table className="runs">
                <thead><tr><th>Run</th><th>Waits for</th><th>Approver was asked to allow</th><th>{check ? `With version ${check.version}` : 'Already sent'}</th></tr></thead>
                <tbody>{parked.map((r) => {
                  const p = check?.plans.find((x) => x.run === r.id);
                  const held = keep.includes(r.id);
                  return (
                    <tr key={r.id}>
                      <td><button className="link" onClick={() => show(r.id)}>{r.id}</button><div className="small soft nw">version {r.version}</div></td>
                      <td data-l="Waits for">{r.question!.ask}<div className="small soft">{ago(r.waited!)}</div></td>
                      <td data-l="Asked to allow">{call(r.question!.action.tool, r.question!.action.input)}</td>
                      <td data-l={check ? `With version ${check.version}` : 'Already sent'}>
                        {!check && (r.sent.length ? r.sent.map((s) => <div key={s.key}>{call(s.tool, s.input)}</div>) : <span className="soft">nothing yet</span>)}
                        {p && <>
                          <span className={`pill ${held ? 'stays' : p.verdict}`}>{held ? `Stays on ${r.version}` : p.verdict === 'stays' ? `Stays on ${r.version}` : VERDICT[p.verdict]}</span>
                          <div className="small" style={{ marginTop: 3 }}>{held ? 'Kept back by you.' : p.reasons[0]}{!held && p.reasons.length > 1 && <details><summary>{plural(p.reasons.length - 1, 'more reason')}</summary>{p.reasons.slice(1).map((x) => <div key={x}>{x}</div>)}</details>}</div>
                          {p.verdict !== 'stays' && <button className="link small" onClick={() => setKeep(held ? keep.filter((x) => x !== r.id) : [...keep, r.id])}>{held ? 'Undo' : `Keep on version ${r.version}`}</button>}
                        </>}
                      </td>
                    </tr>
                  );
                })}</tbody>
              </table></div>
            )}
            {check && counts && (
              <div className="ship">
                <button className="main" onClick={deploy} disabled={busy}>Deploy this change</button>
                <span>Version {check.version}: {counts.moves} move, {counts.asks_again} ask again, {counts.stays} stay on the old version. Model steps to run again: about {cost(paid)}.</span>
              </div>
            )}
          </section>
        </div>

        {check && check.plans.length > 0 && (
          <section className="wide">
            <h2>The same {plural(check.plans.length, 'run')}, shipped in the usual ways</h2>
            <div className="scroll"><table>
              <thead><tr><th className="first">Way to ship</th><th className="num">Sent twice</th><th className="num">Calls nobody approved</th><th className="num">New steps skipped</th><th className="num">People asked again</th><th className="num">Left on the old version</th></tr></thead>
              <tbody>{([['restart', 'Restart each run on the new version'], ['carryOn', 'Go on at the same step with the new code'], ['leave', 'Let each run finish on its old version'], ['check', 'This check, as advised']] as const).map(([k, title]) => {
                const t = check.options[k];
                return <tr key={k} className={k === 'check' ? 'best' : ''}><td className="first">{title}</td><td className="num">{t.repeated}{t.repeatedUsd > 0 && ` ($${t.repeatedUsd.toFixed(2)})`}</td><td className="num">{t.unapproved}</td><td className="num">{t.skipped}</td><td className="num">{t.asked}</td><td className="num">{t.old}</td></tr>;
              })}</tbody>
            </table></div>
            <p className="small soft" style={{ marginTop: 8 }}>Counted from the runs above, using what each has already sent and what its approver was shown.</p>
          </section>
        )}

        {rest.length > 0 && (
          <section className="wide">
            <h2>Other runs</h2>
            <div className="scroll"><table className="runs">
              <thead><tr><th>Run</th><th>State</th><th>Sent</th><th className="num">Model cost</th></tr></thead>
              <tbody>{rest.map((r) => <tr key={r.id}>
                <td><button className="link" onClick={() => show(r.id)}>{r.id}</button> <span className="small soft">version {r.version}</span></td>
                <td data-l="State"><span className={`pill ${r.status === 'done' ? 'good' : r.status === 'failed' ? 'bad' : r.status === 'declined' ? 'warn' : 'info'}`}>{STATUS[r.status]}</span> <span className="small">{r.error}</span></td>
                <td data-l="Sent">{r.sent.length ? r.sent.map((s) => <div key={s.key}>{call(s.tool, s.input)}</div>) : 'nothing'}</td>
                <td data-l="Model cost" className="num">{cost(r.cost)}</td>
              </tr>)}</tbody>
            </table></div>
          </section>
        )}
        <Events key={flow.name} flow={flow} done={load} open={show} />
      </main>
      <footer>Invented data. Orders, pull requests, refunds and messages live in tables of this app, and nothing leaves it. {state.model ? 'Model steps call a language model, and each text says whether the model or a rule wrote it.' : 'No model is connected, so model steps use the fallback text of the workflow.'} Only this browser sees this workspace.</footer>
      {open && <RunPanel key={open} id={open} tick={tick} close={() => { location.hash = ''; }} changed={() => { setCheck(undefined); setNotice(undefined); return load(); }} />}
    </>
  );
}

function RunPanel({ id, tick, close, changed }: { id: string; tick: number; close: () => void; changed: () => Promise<void> }) {
  const [run, setRun] = useState<Detail>();
  const [notice, setNotice] = useState<Notice>();
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLElement>(null);
  useEffect(() => { let on = true; api<Detail>(`/api/runs/${id}`).then((r) => on && setRun(r), (e) => on && setNotice(failed(e))); return () => { on = false; }; }, [id, tick]);
  useEffect(() => {
    const back = document.activeElement as HTMLElement | null;
    box.current?.focus();
    document.body.style.overflow = 'hidden';
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') close(); };
    addEventListener('keydown', key);
    return () => { removeEventListener('keydown', key); document.body.style.overflow = ''; back?.focus?.(); };
  }, []);
  const answer = async (card: Card, approve: boolean, kill = false) => {
    if (busy) return;
    setBusy(true); setNotice(undefined);
    try { await api(`/api/cards/${card.id}`, { approve, kill_worker: kill }); } catch (e) { setNotice(failed(e)); }
    await changed().catch((e) => setNotice(failed(e)));
    setBusy(false);
  };
  const moving = run && (run.status === 'queued' || run.status === 'running');
  return (
    <>
      <div className="shade" onClick={close} />
      <aside role="dialog" aria-modal="true" aria-label={`Run ${id}`} ref={box} tabIndex={-1}>
        <div className="row"><h2 style={{ margin: 0, marginRight: 'auto' }}>Run {id}</h2><button onClick={close}>Close</button></div>
        {run && <p className="soft">{run.workflow} version {run.version}. {moving ? 'The worker is moving it now.' : `${STATUS[run.status]}.`} {run.error}</p>}
        {notice && <Box notice={notice} />}
        {run && <>
          <h3>Messages the approvers got</h3>
          {run.cards.length === 0 && <p className="soft">None yet.</p>}
          {run.cards.map((c) => (
            <div key={c.id} className={`msg ${c.status}`}>
              <div className="small soft">To {c.question.ask}, version {c.version}, {ago(c.waited)}{c.waited >= 90 && ' ago'}</div>
              <p><b>Allow this?</b> {call(c.question.action.tool, c.question.action.input)}</p>
              {c.status === 'open' && <div className="row">
                <button className="main" disabled={busy} onClick={() => answer(c, true)}>Approve</button>
                <button disabled={busy} onClick={() => answer(c, false)}>Decline</button>
                <button disabled={busy} onClick={() => answer(c, true, true)}>Approve and kill the worker</button>
              </div>}
              {c.status === 'replaced' && <div className="row"><span className="pill warn">Withdrawn by a deploy</span><button disabled={busy} onClick={() => answer(c, true)}>Approve the old message</button></div>}
              {(c.status === 'approved' || c.status === 'declined') && <span className={`pill ${c.status === 'approved' ? 'good' : 'bad'}`}>{c.status === 'approved' ? 'Approved' : 'Declined'}</span>}
            </div>
          ))}
          <h3>What the outside systems received</h3>
          {run.sent.length === 0 ? <p className="soft">Nothing.</p> : <div className="scroll"><table><thead><tr><th>Call</th><th className="num">Asked for</th><th className="num">Carried out</th></tr></thead>
            <tbody>{run.sent.map((s) => <tr key={s.key}><td style={{ overflowWrap: 'anywhere' }}>{call(s.tool, s.input)}</td><td className="num">{s.calls}</td><td className="num">1</td></tr>)}</tbody></table></div>}
          <h3>Trace</h3>
          <ol className="trace">{run.trace.map((t) => t.type === 'note'
            ? <li key={t.n} className={`note n-${t.tone}`}><span className={t.tone}>{t.text}</span></li>
            : <li key={t.n} className={`${t.effect}${t.void ? ' void' : ''}`}>
              <b>{t.step}</b> <span className="small soft">{t.tool ?? t.kind}, version {t.version}, {t.kind === 'approval' ? t.worker : `worker ${t.worker}`}{t.void && ', no longer counts'}</span>
              <div className="small">{t.kind === 'approval' ? '' : t.kind === 'model' ? t.output.text : t.effect === 'write' ? Object.entries(t.input).map(([k, v]) => value(k, v)).join(', ') : Object.entries(t.output).map(([k, v]) => `${k} ${v}`).join(', ')}</div>
              {t.note && <div className="small soft">{t.note}{t.kind === 'model' && ` ${t.tokens_in} tokens in, ${t.tokens_out} out, ${cost(t.cost)}.`}</div>}
            </li>)}</ol>
        </>}
        {!run && !notice && <p className="soft">Loading the run.</p>}
      </aside>
    </>
  );
}

function Events({ flow, done, open }: { flow: Workflow; done: () => Promise<void>; open: (run: string) => void }) {
  const [payload, setPayload] = useState(() => JSON.stringify(flow.name === 'refund-request' ? { issue: 'SUP-500', label: 'refund', order: 'A-2010' } : { pull: 'PR-314', label: 'dependencies' }, null, 2));
  const [notice, setNotice] = useState<Notice>();
  const [busy, setBusy] = useState(false);
  const send = async () => {
    if (busy) return;
    let fields: unknown;
    try { fields = JSON.parse(payload); } catch (e) { setNotice({ tone: 'bad', text: `The payload is not valid JSON. ${(e as Error).message}` }); return; }
    setBusy(true);
    try {
      const r = await api<{ run: string; duplicate: boolean; message: string }>('/api/events', { source: flow.trigger.source, event: flow.trigger.event, payload: fields });
      setNotice({ tone: r.duplicate ? 'warn' : 'good', text: r.message, run: r.run });
      await done();
    } catch (e) { setNotice(failed(e)); }
    setBusy(false);
  };
  return (
    <section className="wide">
      <h2>Start a run with an event</h2>
      <p className="small soft">{flow.name} listens to <code>{flow.trigger.source}</code> <code>{flow.trigger.event}</code> with {Object.entries(flow.trigger.when).map(([k, v]) => `${k} ${v}`).join(', ') || 'any fields'}. The field <code>{flow.trigger.key}</code> makes an event unique, so a second delivery starts nothing.</p>
      <label>Payload<textarea className="mono" rows={5} spellCheck={false} value={payload} onChange={(e) => setPayload(e.target.value)} /></label>
      {notice && <Box notice={notice} open={open} />}
      <button onClick={send} disabled={busy}>Send event</button>
    </section>
  );
}

createRoot(document.getElementById('root')!).render(<App />);
