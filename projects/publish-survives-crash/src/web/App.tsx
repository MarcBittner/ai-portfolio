import { useCallback, useEffect, useRef, useState } from 'react';

type Step = { id: string; state: string; attempt: number; note: string | null; goneAt: number | null; backAt: number | null };
type State = {
  id: string;
  live: number;
  broken: boolean;
  serverDown: boolean;
  run: { result: 'running' | 'published' | 'rejected' | 'failed'; steps: Step[]; events: number } | null;
  counts: { bundle: string | null; migrations: number; switches: number; orders: number };
};

const STEPS: Record<string, [string, string]> = {
  build: ['Build', 'pack the new code for release'],
  changeDatabase: ['Change the database', 'add a pick-up time column'],
  startPreview: ['Start a preview', 'version 2 at a hidden test address'],
  checkPreview: ['Check it', 'place a test order on the preview'],
  switchVisitors: ['Switch visitors over', 'customers get version 2'],
};
const at = (t: number) => new Date(t).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });

async function post(url: string, body: unknown = {}) {
  return fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
}

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [problem, setProblem] = useState('');
  const [broken, setBroken] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const id = useRef<string | null>(sessionStorage.getItem('visitor'));

  const active = useRef(false);

  const visit = useCallback(async () => {
    const res = await post('/api/visit', { id: id.current });
    const body = await res.json();
    if (!res.ok) return setProblem(body.error);
    id.current = body.id;
    sessionStorage.setItem('visitor', body.id);
    setState(body);
    setProblem('');
  }, []);

  useEffect(() => {
    void visit();
    let busy = false;
    let ticks = 0;
    const timer = setInterval(async () => {
      // Nothing moves on an idle page, so it asks only every 5 seconds then.
      if (busy || !id.current || (!active.current && ++ticks % 10)) return;
      busy = true;
      try {
        const res = await fetch(`/api/v/${id.current}`);
        if (res.status === 404) await visit();
        else if (res.ok) {
          const next = await res.json();
          if (next.id === id.current) setState(next);
          setProblem('');
        }
      } catch {
        setProblem('No connection to the demo. Trying again.');
      } finally {
        busy = false;
      }
    }, 500);
    return () => clearInterval(timer);
  }, [visit]);

  const publish = useCallback(async () => {
    const res = await post(`/api/v/${id.current}/publish`, { broken });
    active.current = true;
    setWaiting(res.status === 429);
  }, [broken]);

  useEffect(() => {
    if (!waiting) return;
    const timer = setTimeout(publish, 2000);
    return () => clearTimeout(timer);
  });

  async function startOver() {
    await post(`/api/v/${id.current}/reset`);
    setBroken(false);
    await visit();
  }

  const run = state?.run;
  const running = run?.result === 'running';
  active.current = running || waiting;
  const retried = run?.steps.filter((s) => s.attempt > 1) ?? [];

  let headline = 'Version 1 is live. Nothing is being published.';
  let tone = 'bg-stone-200';
  if (waiting) [headline, tone] = ['Waiting line: 3 others are publishing right now. Yours starts when one is done.', 'bg-amber-200'];
  else if (state?.serverDown) [headline, tone] = [`Server stopped. Customers still see version ${state.live}. It restarts by itself in a few seconds.`, 'bg-red-200'];
  else if (running) [headline, tone] = [`Publishing. Customers see version ${state?.live}.`, 'bg-sky-200'];
  else if (run?.result === 'published') [headline, tone] = ['Published. Customers now see version 2.', 'bg-emerald-200'];
  else if (run?.result === 'rejected') [headline, tone] = ['Version 2 failed the check. Customers stay on version 1.', 'bg-amber-200'];
  else if (run?.result === 'failed') [headline, tone] = ['Publishing did not finish. Customers stay on the version they had. Start over.', 'bg-amber-200'];

  return (
    <main className="mx-auto max-w-5xl px-3 py-3 sm:px-5 sm:py-5">
      <h1 className="text-xl font-bold leading-tight sm:text-3xl">Publish an app update that survives a server dying halfway</h1>
      <p className="mt-1.5 text-sm leading-snug sm:text-base">
        A made-up bakery’s order page is online, and one button updates it to version 2, which adds a pick-up time, in five steps. Stop the updating
        server halfway: customers keep ordering, because another server shows their page, and the stopped one restarts by itself and finishes, changing
        nothing twice.
      </p>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        {run && !running ? (
          <button onClick={startOver} className="rounded-lg bg-stone-900 px-4 py-2 text-sm font-semibold text-white">
            Start over
          </button>
        ) : (
          <button onClick={publish} disabled={!state || running || waiting} className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">
            Publish version 2
          </button>
        )}
        <button
          onClick={() => post(`/api/v/${id.current}/stop`)}
          disabled={!running || state?.serverDown}
          className="rounded-lg border-2 border-red-700 px-3 py-1.5 text-sm font-semibold text-red-700 disabled:opacity-40"
        >
          Stop the server now
        </button>
        <label className="flex items-center gap-1.5 text-sm">
          <input type="checkbox" checked={run ? !!state?.broken : broken} disabled={!!run || waiting} onChange={(e) => setBroken(e.target.checked)} />
          Version 2 is broken (fails the test, so stays unpublished)
        </label>
      </div>

      <p role="status" className={`mt-2 rounded-lg px-3 py-1.5 text-sm font-medium ${tone}`}>
        {problem || headline}
      </p>

      <div className="mt-2 grid gap-3 md:grid-cols-[1fr_20rem]">
        <ol className="space-y-1">
          {Object.entries(STEPS).map(([key, [name, what]], i) => {
            const s = run?.steps.find((x) => x.id === key);
            const gone = state?.serverDown && s && ['running', 'retrying', 'waiting'].includes(s.state);
            const shown = !s ? 'todo' : gone ? 'stopped' : s.state;
            const look: Record<string, string> = {
              todo: 'border-stone-200 bg-white text-stone-500',
              waiting: 'border-sky-300 bg-sky-50',
              running: 'border-sky-500 bg-sky-100',
              retrying: 'border-amber-500 bg-amber-50',
              stopped: 'border-red-500 bg-red-50',
              done: 'border-emerald-500 bg-emerald-50',
              failed: 'border-amber-600 bg-amber-100',
            };
            const word: Record<string, string> = { todo: '', waiting: 'next', running: 'running…', retrying: 'trying again', stopped: 'server gone', done: '✓ done', failed: '✗ failed' };
            return (
              <li key={key} className={`rounded-lg border px-2.5 py-1 text-sm ${look[shown]}`}>
                <div className="flex items-baseline justify-between gap-2">
                  <span>
                    <b>
                      {i + 1}. {name}
                    </b>
                    <span className="text-xs">: {what}</span>
                  </span>
                  <span className="shrink-0 text-xs font-semibold">{word[shown]}</span>
                </div>
                {s && s.attempt > 1 && (
                  <div className="text-xs text-red-800">
                    {s.goneAt ? `Server last heard from at ${at(s.goneAt)}. ` : ''}
                    Attempt {s.attempt}
                    {s.backAt ? `, started ${at(s.backAt)}.` : ' is waiting for the server.'}
                  </div>
                )}
                {s?.note && <div className="text-xs text-stone-700">{s.note}</div>}
              </li>
            );
          })}
        </ol>

        <section aria-label="The live app, as customers see it">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-stone-500">Live app, as customers see it</h2>
          {state && <iframe key={`${state.id}-${state.live}`} title="The bakery's order form" src={`/v/${state.id}/app/`} className="mt-1 h-80 w-full rounded-lg border-2 border-stone-300 bg-white" />}
        </section>
      </div>

      {run && !running && (
        <p className="mt-3 text-sm">
          Counted in the database after this run: database change recorded {state!.counts.migrations} time, visitors switched {state!.counts.switches}{' '}
          {state!.counts.switches === 1 ? 'time' : 'times'}, built bundle <code>{state!.counts.bundle}</code>
          {retried.length ? `; ${retried.length} ${retried.length === 1 ? 'step was' : 'steps were'} tried again.` : '.'}
        </p>
      )}

      <p className="mt-3 text-xs text-stone-600">
        Steps are slowed to 3 seconds so you can press Stop. The list of steps comes from Temporal, a free program that writes down every
        step{run ? ` (${run.events} lines so far)` : ''}. Your test bakery is deleted after 15 minutes.
      </p>
      <HowItWorks />
    </main>
  );
}

function HowItWorks() {
  const box = (x: number, y: number, w: number, a: string, b: string) => (
    <g>
      <rect x={x} y={y} width={w} height={46} rx={8} fill="#fff" stroke="#57534e" />
      <text x={x + w / 2} y={y + 20} textAnchor="middle" fontSize="12" fontWeight="600">
        {a}
      </text>
      <text x={x + w / 2} y={y + 36} textAnchor="middle" fontSize="10" fill="#57534e">
        {b}
      </text>
    </g>
  );
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer font-semibold">How it works</summary>
      <svg viewBox="0 0 360 210" className="mt-2 w-full max-w-md" role="img" aria-label="Temporal hands each step to a worker process; the worker writes to Postgres; the web server reads which version is live from Postgres">
        {box(5, 5, 160, 'Temporal server', 'keeps the record of each step')}
        {box(195, 5, 160, 'Publishing server', 'one process per visitor')}
        {box(100, 90, 160, 'Postgres', 'bundles, orders, live version')}
        {box(100, 160, 160, 'Web server (Hono)', 'answers customers')}
        <path d="M165 28H195M265 51 215 90M180 160V136" stroke="#57534e" strokeWidth="1.5" fill="none" />
      </svg>
      <ul className="mt-2 list-disc space-y-1 pl-5">
        <li>“Stop the server now” kills the publishing process outright (SIGKILL). The web server is another process, so customers keep being served.</li>
        <li>
          Temporal notices that the process has gone quiet and tries the step again on the new one. Each step is written so that running it twice changes
          nothing: a bundle is named by its content, the database change and the switch are each recorded once.
        </li>
        <li>The database change only adds an empty column, so version 1 works with it, and a version 2 that fails the check can simply be left unswitched.</li>
        <li>This demo uses Temporal’s development server on one machine. A real hosting service runs a Temporal cluster or Temporal Cloud.</li>
        <li>
          Temporal’s documentation:{' '}
          <a className="underline" href="https://docs.temporal.io/workflow-execution">
            workflow execution
          </a>{' '}
          and{' '}
          <a className="underline" href="https://docs.temporal.io/activity-definition">
            activities that can safely run again
          </a>
          . Cloudflare’s{' '}
          <a className="underline" href="https://developers.cloudflare.com/workers/versions-and-deployments/">
            versions and deployments
          </a>{' '}
          describes the same idea: fixed versions, and a deployment that says which one gets the traffic.
        </li>
      </ul>
    </details>
  );
}
