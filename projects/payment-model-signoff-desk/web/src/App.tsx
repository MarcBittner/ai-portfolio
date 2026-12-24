import { useCallback, useEffect, useRef, useState } from 'react';
import { useApolloClient, useQuery } from '@apollo/client/react';
import { Alert, Button, Label, Select, TextInput } from '@trussworks/react-uswds';
import { Board } from './Board';
import { History } from './History';
import { Packages } from './Packages';
import { SectionPage } from './SectionPage';
import { remember, room, saidWrong } from './client';
import { CreatePlanDocument, HeartbeatDocument, OnePlanDocument, PlanListDocument, ResetSampleDataDocument } from './generated';
import { link, useRoute } from './route';
import { startedOver } from './text';

const BEAT = 5000;
const IDLE = 5 * 60 * 1000;
const FRESH = 'This plan was reset in another window or by a restart. You are looking at a fresh sample.';

/** Asks for the plan again when somebody else moved it. Stops while the page is hidden or left alone. */
function useOthersChanges(id: string, revision: number | undefined, refetch: () => void) {
  const client = useApolloClient();
  const known = useRef(revision);
  useEffect(() => { known.current = revision; }, [revision]);
  useEffect(() => {
    if (!id) return;
    let last = Date.now();
    const touch = () => { last = Date.now(); };
    const beat = setInterval(async () => {
      if (document.hidden || Date.now() - last > IDLE) return;
      try {
        // no-cache: writing a bare revision into the cache would make the screen claim it has shown
        // answers it never fetched, and a sign-off sends that revision.
        const { data } = await client.query({ query: HeartbeatDocument, variables: { id }, fetchPolicy: 'no-cache' });
        if (data && data.plan?.revision !== known.current) refetch();
      } catch { /* the next beat tries again; a save reports its own failure */ }
    }, BEAT);
    for (const e of ['pointerdown', 'keydown', 'focus']) addEventListener(e, touch);
    return () => {
      clearInterval(beat);
      for (const e of ['pointerdown', 'keydown', 'focus']) removeEventListener(e, touch);
    };
  }, [client, id, refetch]);
}

export function App() {
  const client = useApolloClient();
  const route = useRoute();
  const [note, setNote] = useState<{ type: 'success' | 'error' | 'info'; text: string; below?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState('');
  const [epoch, setEpoch] = useState(0);
  const list = useQuery(PlanListDocument, { fetchPolicy: 'cache-and-network' });
  const plans = list.data?.plans ?? [];
  const id = plans.some((p) => p.id === route.plan) ? route.plan : (plans[0]?.id ?? '');
  const one = useQuery(OnePlanDocument, { variables: { id }, skip: !id });
  const plan = one.data?.plan;
  const { refetch: again } = one;
  const { refetch: relist } = list;

  const refresh = useCallback(async () => {
    const r = await again().catch(() => null);
    if (r?.data && !r.data.plan) {
      await relist().catch(() => null);
      setNote({ type: 'info', text: FRESH });
    }
  }, [again, relist]);
  useOthersChanges(id, plan?.revision, refresh);

  const below = useRef<HTMLDivElement>(null);
  useEffect(() => { if (note?.below) below.current?.scrollIntoView({ block: 'nearest' }); }, [note]);

  const last = useRef<{ id: string; revision: number } | null>(null);
  useEffect(() => {
    if (!plan) return;
    if (startedOver(last.current, plan)) {
      setEpoch((n) => n + 1);
      setNote({ type: 'info', text: FRESH });
    } else if (last.current?.id === plan.id && last.current.revision !== plan.revision) {
      setNote(null); // it spoke about the plan before this change
    }
    last.current = { id: plan.id, revision: plan.revision };
  }, [plan]);

  const place = `${id}/${route.page}/${route.section}`;
  const shown = useRef('');
  useEffect(() => {
    if (!plan) return;
    document.title = `${plan.name} | Payment model sign-off desk`;
    if (shown.current && shown.current !== place) {
      scrollTo(0, 0);
      document.querySelector<HTMLElement>('main h1')?.focus();
    }
    shown.current = place;
  }, [plan, place]);

  async function act(run: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setNote(null);
    try { await run(); } catch (e) { setNote({ type: 'error', text: saidWrong(e), below: true }); } finally { setBusy(false); }
  }

  const reset = () => act(async () => {
    const { data } = await client.mutate({ mutation: ResetSampleDataDocument });
    await client.clearStore();
    await relist();
    location.hash = link(data!.resetSampleData[0]!.id);
    setEpoch((n) => n + 1);
    setNote({ type: 'success', text: 'The sample plans are back as they were.' });
  });

  const create = () => act(async () => {
    const { data } = await client.mutate({ mutation: CreatePlanDocument, variables: { name } });
    const r = data!.createPlan;
    if (r.__typename === 'Refused') { setNote({ type: 'error', text: r.reasons.join(' '), below: true }); return; }
    await relist();
    setName('');
    location.hash = link(r.plan.id);
    setNote({ type: 'success', text: `${r.plan.name} is open and blank. Open a section to fill it in.` });
  });

  const share = () => act(async () => {
    const url = `${location.origin}/?room=${room}${location.hash}`;
    try {
      await navigator.clipboard.writeText(url);
      setNote({ type: 'success', text: 'Link copied. Whoever opens it works on this same copy of the plans, and you see their changes.', below: true });
    } catch {
      setNote({ type: 'info', text: `Send this address to a colleague to work on the same copy: ${url}`, below: true });
    }
  });

  const tab = (page: 'board' | 'history' | 'packages', text: string) => (
    <li>
      <a href={link(id, page === 'board' ? '' : page)} aria-current={route.page === page ? 'page' : undefined}>{text}</a>
    </li>
  );

  const failed = !plan && (list.error || one.error);
  return (
    <>
      <a className="usa-skipnav" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to main content</a>
      <header className="top">
        <div className="wrap top-row">
          <span className="brand">Payment model sign-off desk</span>
          <span className="small">Demo with invented plans and house rules. Not a government site.</span>
        </div>
      </header>
      <section className="bar" aria-label="Plan">
        <div className="wrap bar-row">
          <div className="pick">
            <Label htmlFor="plan">Model plan</Label>
            <Select id="plan" name="plan" value={id} onChange={(e) => { location.hash = link(e.target.value); }}>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </Select>
          </div>
          <nav aria-label="Plan pages"><ul>{tab('board', 'Sign-offs')}{tab('history', 'History')}{tab('packages', 'Clearance packages')}</ul></nav>
        </div>
      </section>
      <main id="main" tabIndex={-1} className="wrap">
        <div role="status" aria-live="polite">
          {note && !note.below && <Alert type={note.type} slim>{note.text}</Alert>}
        </div>
        {failed ? (
          <>
            <h1 tabIndex={-1}>The plans did not load</h1>
            <p>{saidWrong(failed)}</p>
            <Button type="button" onClick={() => { void relist().catch(() => null); if (id) void again().catch(() => null); }}>Try again</Button>
          </>
        ) : !plan ? <p>Loading the plans.</p>
          : route.page === 'history' ? <History plan={plan} />
          : route.page === 'packages' ? <Packages plan={plan} />
          : route.page === 'section' ? <SectionPage key={`${place}/${epoch}`} plan={plan} sectionId={route.section} refresh={refresh} />
          : <Board key={`${id}/${epoch}`} plan={plan} refresh={refresh} />}
      </main>
      <footer className="wrap foot">
        <div ref={below} className="foot-said" role="status" aria-live="polite">
          {note?.below && <Alert type={note.type} slim>{note.text}</Alert>}
        </div>
        <div>
          <h2>Use your own plan</h2>
          <form onSubmit={(e) => { e.preventDefault(); void create(); }}>
            <Label htmlFor="name">Name of the new plan</Label>
            <div className="line">
              <TextInput id="name" name="name" type="text" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
              <Button type="submit">Start a blank plan</Button>
            </div>
          </form>
        </div>
        <div>
          <h2>Work on it with somebody</h2>
          <p>Every visitor gets a separate copy of the plans. Copy the link to let a colleague into yours.</p>
          <Button type="button" outline onClick={share}>Copy link to this copy</Button>
        </div>
        <div>
          <h2>Start over</h2>
          <p>Puts both sample plans back. This deletes your changes and the plans you started.</p>
          <Button type="button" outline onClick={reset}>Reset sample data</Button>
        </div>
      </footer>
    </>
  );
}

const roles = ['Model lead', 'Timeline lead', 'Participants lead', 'Beneficiaries lead', 'Payment lead', 'Operations lead', 'Evaluation lead'];

export function useRole(): [string, React.ReactNode] {
  const [role, set] = useState(() => {
    try { const r = localStorage.getItem('signoff-role') ?? ''; return roles.includes(r) ? r : 'Model lead'; } catch { return 'Model lead'; }
  });
  const node = (
    <div className="pick">
      <Label htmlFor="role">You are the</Label>
      <Select id="role" name="role" value={role} onChange={(e) => { set(e.target.value); remember('signoff-role', e.target.value); }}>
        {roles.map((r) => <option key={r}>{r}</option>)}
      </Select>
    </div>
  );
  return [role, node];
}
