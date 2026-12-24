'use client';
import { formatCents } from 'money-flow-breaker/compare';
import type { ReactNode } from 'react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { allGuards, call, caseTitle, follow, sameGuards } from '../lib/api';
import type { Cell, Guards, Item, KillResult, KillStep, MapView, PairsResult, Progress, Replay, State, Task } from '../lib/api';
import { LOOK } from '../lib/look';
import { Compare } from './Compare';
import { MapTable } from './MapTable';
import { ReplayPanel } from './ReplayPanel';

const RETURNED = 'handover/payout returned: refused later [cash]';
const DISPUTED = 'charge/gift disputed after the portfolio was bought: refused later [account]';
const message = (e: unknown) => (e instanceof Error ? e.message : 'Something went wrong.');
const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="panel min-w-0 scroll-mt-4 space-y-4">
      <h2 className="text-xl font-bold">{title}</h2>
      {children}
    </section>
  );
}
const show = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }), 50);
/** The number of pairs is known only when the single breaks are done. */
const timeLeft = ({ done, total, runsPerSecond }: Progress) => (total > 1000 && runsPerSecond > 0 ? ` About ${Math.max(1, Math.round((total - done) / runsPerSecond / 60))} minutes left.` : '');
const inLine = (t: Task<unknown, unknown> | null) => (t?.state === 'waiting' && t.place > 0 ? `You are number ${t.place} in line.` : null);

export function Breaker({ initial }: { initial: State | null }) {
  const [state, setState] = useState(initial);
  useEffect(() => {
    if (state?.ready || state?.failure) return;
    const timer = setInterval(() => void call<State>('GET', 'state').then(setState, () => {}), 1500);
    return () => clearInterval(timer);
  }, [state]);
  if (state?.first && state.safe) return <Ready state={state} first={state.first} safe={state.safe} />;
  return (
    <main className="mx-auto max-w-[1360px] space-y-4 p-4 sm:p-6">
      <h1 className="text-3xl font-bold sm:text-4xl">Can this $1,000 get lost, or be paid out twice?</h1>
      <p role="status">{state?.failure ?? 'The flow is being broken in every place right now. The two counts appear here in a few seconds.'}</p>
    </main>
  );
}

function Count({ map, name, loud }: { map: MapView; name: string; loud: boolean }) {
  return (
    <div className={`rounded-xl border p-4 ${map.wrong ? 'border-red-300 bg-red-50' : 'border-emerald-300 bg-emerald-50'}`}>
      <p className={`font-bold ${loud ? 'text-2xl sm:text-3xl' : 'text-2xl'}`}>
        {name}: {map.wrong} of {map.total}
        {map.wrong || name === 'First version' ? ' breaks go wrong' : ''}
      </p>
      <p className="mt-1 text-sm text-stone-700">
        {map.asks ? `${map.asks} stop safely with a question for a person. It makes more calls and saves, so there is more to break. ` : ''}Counted by running it: {seconds(map.ms)}, {map.runsPerSecond} runs per second.
      </p>
    </div>
  );
}

function Ready({ state, first, safe }: { state: State; first: MapView; safe: MapView }) {
  const FIRST = allGuards(state, false);
  const SAFE = allGuards(state, true);
  const [map, setMap] = useState<MapView>(first);
  const [guards, setGuards] = useState<Guards>(FIRST);
  const [mapTask, setMapTask] = useState<Task<Progress, MapView> | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);

  const [cell, setCell] = useState<Cell | null>(null);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [step, setStep] = useState(0);
  const [replayBusy, setReplayBusy] = useState(false);
  const [replayError, setReplayError] = useState<string | null>(null);

  const [items, setItems] = useState<Item[]>([]);
  const [kill, setKill] = useState<Task<{ steps: KillStep[] }, KillResult> | null>(null);
  const [killError, setKillError] = useState<string | null>(null);
  const [pairs, setPairs] = useState<Task<Progress, PairsResult> | null>(null);
  const [pairsError, setPairsError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [tour, setTour] = useState<number | null>(null);
  const latestMap = useRef(0);
  const resets = useRef(0);
  const latestReplay = useRef(0);

  const loadItems = useCallback(() => void call<Item[]>('GET', 'questions').then(setItems, () => {}), []);
  useEffect(loadItems, [loadItems]);

  /* ---- the map ---- */

  const switchVersion = (on: boolean) => {
    latestMap.current++;
    setMapTask(null);
    setMapError(null);
    setGuards(on ? SAFE : FIRST);
    setMap(on ? safe : first);
    setCell(null);
  };
  const runMap = async (next: Guards, again = false) => {
    const mine = ++latestMap.current;
    setGuards(next);
    setMapError(null);
    setCell(null);
    try {
      const still = () => mine === latestMap.current;
      const done = await follow<Progress, MapView>('map', { guards: next, again }, (t) => still() && setMapTask(t), still);
      if (!still()) return;
      if (!done.result) throw new Error('This run was stopped because the page was away. Set the switch again.');
      setMap(done.result);
    } catch (e) {
      if (mine !== latestMap.current) return;
      setMapTask(null);
      setGuards(map.guards);
      setMapError(message(e));
    }
  };
  const mapBusy = mapTask?.state === 'waiting' || mapTask?.state === 'running';

  /* ---- one case ---- */

  const take = (r: Replay, at = r.from) => {
    setReplay(r);
    setStep(at);
    loadItems();
    show('replay');
  };
  const play = async (caseId: string, using: Guards) => {
    const mine = ++latestReplay.current;
    setReplayBusy(true);
    setReplayError(null);
    show('replay');
    try {
      const r = await call<Replay>('POST', 'replays', { guards: using, caseId });
      if (mine === latestReplay.current) take(r);
    } catch (e) {
      if (mine === latestReplay.current) setReplayError(message(e));
    } finally {
      if (mine === latestReplay.current) setReplayBusy(false);
    }
  };
  const openCell = (c: Cell) => {
    setCell(c);
    void play(c.cases[0]!.id, map.guards);
  };
  const openCase = (caseId: string, version: MapView) => {
    setCell(version.cells.find((c) => c.cases.some((x) => x.id === caseId)) ?? null);
    return play(caseId, version.guards);
  };
  const worst = () => {
    switchVersion(false);
    void openCase(state.worst, first);
  };
  const answer = async (runId: string, key: string, action: string) => {
    const mine = ++latestReplay.current;
    setReplayBusy(true);
    setReplayError(null);
    show('replay');
    try {
      const r = await call<Replay>('POST', 'answers', { runId, key, action });
      if (mine !== latestReplay.current) return;
      setCell(null);
      // A new request runs on after the answer, so its steps are shown. Otherwise the result is.
      const at = r.frames.findLastIndex((f) => f.who === 'Person');
      take(r, r.frames.length - at > 2 ? at : r.frames.length - 1);
    } catch (e) {
      if (mine === latestReplay.current) setReplayError(message(e));
      loadItems();
    } finally {
      if (mine === latestReplay.current) setReplayBusy(false);
    }
  };

  /* ---- real processes and pairs ---- */

  const startKill = async (using: Guards) => {
    setKillError(null);
    const mine = resets.current;
    const still = () => mine === resets.current;
    try {
      const done = await follow<{ steps: KillStep[] }, KillResult>('kill', { guards: using }, (t) => still() && setKill(t), still);
      if (still() && done.state === 'stopped') throw new Error('This run was stopped because the page was away. Press the button again.');
    } catch (e) {
      if (still()) setKillError(message(e));
    }
  };
  const startPairs = async () => {
    setPairsError(null);
    const mine = resets.current;
    const still = () => mine === resets.current;
    try {
      await follow<Progress, PairsResult>('pairs', { guards }, (t) => still() && setPairs(t), still);
    } catch (e) {
      if (still()) setPairsError(message(e));
    }
  };
  const reset = async () => {
    resets.current++;
    latestReplay.current++;
    try {
      const { removedRuns } = await call<{ removedRuns: number }>('POST', 'reset');
      switchVersion(false);
      setReplay(null);
      setReplayError(null);
      setReplayBusy(false);
      setItems([]);
      setKill(null);
      setKillError(null);
      setPairs(null);
      setPairsError(null);
      setTour(null);
      setNotice(`Your sample data is reset. ${removedRuns} saved ${removedRuns === 1 ? 'run was' : 'runs were'} removed.`);
    } catch (e) {
      setNotice(message(e));
    }
  };

  const open = items.filter((i) => !i.answer);
  const name = sameGuards(map.guards, FIRST) ? 'First version' : sameGuards(map.guards, SAFE) ? 'Safe version' : 'Your choice of safeguards';
  const red = (row: string) => map.cells.filter((c) => c.row === row && c.verdict !== 'fine' && c.verdict !== 'asks a person');
  const pairsOpen = pairs?.state === 'waiting' || pairs?.state === 'running';
  const killOpen = kill?.state === 'waiting' || kill?.state === 'running';
  const killSteps = kill?.result?.steps ?? kill?.progress?.steps ?? [];

  const withoutAsking = { ...SAFE, askFirst: false };
  const TOUR: { title: string; text: ReactNode; button: string; go: () => void }[] = [
    {
      title: 'Show me the worst one',
      text: 'A worker asks the brokerage for a portfolio of 1,000.00. The brokerage does it, and the worker dies before it writes that down. Press Next and watch the new worker ask again.',
      button: 'Show me the worst one',
      go: worst,
    },
    {
      title: 'Switch the safeguards on, one at a time',
      text: sameGuards(map.guards, withoutAsking) ? (
        <>
          Everything is on except “Ask before repeating”, and {map.wrong} breaks still go wrong. In the row “{state.rows[0]!.title}” it is {red('charge').length === 1 ? 'only ' : ''}{red('charge').map((c) => `“${c.kind}”`).join(', ')}: the payment company honours a key, but forgets it after 24 hours. The other three rows are the brokerage, which ignores keys.
        </>
      ) : (
        'Try the six switches. Or see at once what is left when only “Ask before repeating” is off.'
      ),
      button: 'All on except “Ask before repeating”',
      go: () => {
        void runMap(withoutAsking);
        show('map');
      },
    },
    {
      title: 'The false “done”',
      text: 'The student chose cash and mistyped the account number. The first version says “Paid”, and two banking days later the money comes back. Then press Safe version: it only ever said “on its way”. At the end, press Send corrected number.',
      button: 'Open “refused later”',
      go: () => {
        switchVersion(false);
        void openCase(RETURNED, first);
      },
    },
    {
      title: 'A question for a person',
      text: 'The donor’s bank takes the gift back after the portfolio was bought. The safe version takes nothing from the student and asks a person. Choose one of the two actions.',
      button: 'Open the disputed gift',
      go: () => {
        switchVersion(true);
        void openCase(DISPUTED, safe).then(() => show('person'));
      },
    },
    {
      title: 'Kill a real worker',
      text: 'So far a worker was abandoned in the middle. This starts a separate process and ends it with SIGKILL while the brokerage holds its request.',
      button: 'Kill a real worker',
      go: () => {
        show('kill');
        void startKill(guards);
      },
    },
    {
      title: 'Try every pair',
      text: `Two breaks in one run, for the version that is switched on: ${name.toLowerCase()}. Thousands of runs take many minutes on this small server. Watch the count for a moment, then press Stop.`,
      button: 'Try every pair',
      go: () => {
        show('pairs');
        void startPairs();
      },
    },
  ];
  const stop = tour === null ? null : TOUR[tour]!;

  return (
    <>
      <main className={`mx-auto max-w-[1360px] space-y-5 p-4 sm:p-6 ${stop ? 'pb-72 sm:pb-52' : ''}`}>
        <header className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <p className="font-semibold">Money Flow Breaker</p>
            <button className="underline underline-offset-2" onClick={() => void reset()}>Reset sample data</button>
          </div>
          {notice && <p role="status" className="rounded-lg bg-stone-200 px-3 py-2 text-sm">{notice}</p>}
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Can this $1,000 get lost, or be paid out twice?</h1>
          <p className="max-w-3xl text-stone-700">
            One gift buys one student a portfolio. At 18 it moves to the student. We crash, delay and repeat every step of that code, then compare what the student was told, what our records say and what the companies say.
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            <Count map={first} name="First version" loud />
            <Count map={safe} name="Safe version" loud />
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="primary" disabled={replayBusy} onClick={worst}>Show me the worst one</button>
            <button className="secondary" onClick={() => show('compare')}>Compare two exports</button>
            <button className="secondary" onClick={() => setTour(0)}>3-minute tour</button>
          </div>
          <p className="text-sm text-stone-600">The student, the gift and both companies are invented. No money moves.</p>
        </header>

        <Section id="map" title="Every step, every kind of break">
          <div className="flex flex-wrap items-center gap-3">
            <span className="flex overflow-hidden rounded-lg border border-stone-300 text-sm font-semibold">
              {([['First version', FIRST, false], ['Safe version', SAFE, true]] as const).map(([label, g, on]) => (
                <button key={label} className={`px-4 py-2 ${sameGuards(guards, g) ? 'bg-stone-900 text-white' : 'bg-white'}`} aria-pressed={sameGuards(guards, g)} onClick={() => switchVersion(on)}>
                  {label}
                </button>
              ))}
            </span>
            <p className="text-sm" role="status">
              {mapBusy
                ? (inLine(mapTask) ?? `Running the whole map again: ${mapTask?.progress?.done ?? 0} of ${mapTask?.progress?.total ?? '…'}`)
                : `${name}: ${map.wrong} of ${map.total} go wrong. Run at ${map.ranAt.slice(11, 16)} UTC, it took ${seconds(map.ms)}.`}
            </p>
            <button className="text-sm underline underline-offset-2" disabled={mapBusy} onClick={() => void runMap(guards, true)}>Run it again now</button>
            {mapError && <p role="alert" className="text-sm text-red-800">{mapError}</p>}
          </div>
          <div className={mapBusy ? 'opacity-40' : ''} aria-busy={mapBusy}>
            <MapTable state={state} map={map} open={cell} onOpen={openCell} />
          </div>
          <h3 className="font-semibold">Six safeguards. Each one is a branch in the code. Change one, and the whole map is run for that combination, unless it already was.</h3>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {state.guards.map((g) => (
              <label key={g.id} className="flex cursor-pointer gap-3 rounded-lg border border-stone-200 p-3 hover:bg-stone-50">
                <input type="checkbox" role="switch" className="mt-1 size-4 shrink-0 accent-stone-900" checked={guards[g.id] ?? false} onChange={(e) => void runMap({ ...guards, [g.id]: e.target.checked })} />
                <span>
                  <span className="block text-sm font-semibold">{g.label}</span>
                  <span className="mt-0.5 block text-xs text-stone-600">{g.because}</span>
                </span>
              </label>
            ))}
          </div>
        </Section>

        <Section id="replay" title="One break, step by step">
          <ReplayPanel
            state={state}
            replay={replay}
            cell={cell}
            step={step}
            busy={replayBusy}
            error={replayError}
            isFirst={replay !== null && sameGuards(replay.guards, FIRST)}
            isSafe={replay !== null && sameGuards(replay.guards, SAFE)}
            onStep={setStep}
            onCase={(id) => void play(id, replay?.guards ?? map.guards)}
            onVersion={(on) => void play(replay!.caseId, on ? SAFE : FIRST)}
            onAnswer={(key, action) => void answer(replay!.runId, key, action)}
          />
        </Section>

        <Section id="person" title="Needs a person">
          {!open.length && <p className="text-sm text-stone-600">Nothing is waiting. Cases that end with “asks a person” put their question here when you open them.</p>}
          <ul className="space-y-2">
            {open.map((q) => (
              <li key={`${q.runId}${q.key}`} className="rounded-lg border border-sky-300 bg-sky-50 p-3 text-sm">
                <p className="font-semibold">For {q.who}: {q.title}</p>
                <ul className="my-2 list-disc pl-5">{q.facts.map((f) => <li key={f}>{f}</li>)}</ul>
                <div className="flex flex-wrap gap-2">
                  {q.actions.map((a) => (
                    <button key={a.id} className="secondary" disabled={replayBusy} onClick={() => void answer(q.runId, q.key, a.id)}>{a.label}</button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </Section>

        <Section id="kill" title="Kill a real worker">
          <p className="max-w-3xl text-sm text-stone-700">
            In the map a worker is <strong>abandoned</strong>: at the break its code never continues, its database connection is closed so an open transaction rolls back, and a new worker starts on an invented clock. That is fast enough for every case. Here the worker is a separate process that calls the companies over HTTP, and the system ends it with SIGKILL on a real clock. The brokerage sends its message only after worker 2 has had its turn, so a slow machine does not change the result. Both must end the same.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button className="primary" disabled={killOpen} onClick={() => void startKill(guards)}>Kill a real worker</button>
            <span className="text-sm text-stone-600" role="status">{inLine(kill) ?? (killOpen ? 'Running. Two processes have to start, so it can take half a minute.' : `Uses the switches above: ${sameGuards(guards, FIRST) ? 'first version' : sameGuards(guards, SAFE) ? 'safe version' : 'your choice'}.`)}</span>
          </div>
          {killError && <p role="alert" className="text-sm text-red-800">{killError}</p>}
          {killSteps.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs text-stone-600"><tr><th className="py-1 pr-3 font-medium">Time</th><th className="pr-3 font-medium">Process</th><th className="font-medium">What happened</th></tr></thead>
                <tbody>
                  {killSteps.map((s, i) => (
                    <tr key={i} className={`border-t border-stone-100 align-top ${s.text.includes('SIGKILL') ? 'bg-red-50 font-semibold' : ''}`}>
                      <td className="py-1 pr-3 whitespace-nowrap tabular-nums">{(s.ms / 1000).toFixed(2)} s</td>
                      <td className="py-1 pr-3 tabular-nums">{s.pid ?? ''}</td>
                      <td className="py-1">{s.text}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {kill?.result && (
            <p className={`rounded-lg border p-3 text-sm ${kill.result.theirs === kill.result.ours ? 'border-emerald-300 bg-emerald-50' : 'border-red-300 bg-red-50'}`}>
              Brokerage: <strong>{formatCents(kill.result.theirs)}</strong>. Our records: <strong>{formatCents(kill.result.ours)}</strong>. From SIGKILL to finished: {seconds(kill.result.killToFinishedMs)}. The abandoned worker of the map ends with {formatCents(kill.result.abandoned.theirs)} and {formatCents(kill.result.abandoned.ours)}:{' '}
              {kill.result.abandoned.theirs === kill.result.theirs && kill.result.abandoned.ours === kill.result.ours ? 'the same.' : 'not the same.'}
            </p>
          )}
        </Section>

        <Section id="pairs" title="Try every pair">
          <p className="max-w-3xl text-sm text-stone-700">Two breaks in one run. The second is chosen from the record of the run that already has the first, so steps that exist only because something broke are broken too. The single breaks run first. All pairs take many minutes on this small server, and the run stops when you leave the page.</p>
          <div className="flex flex-wrap items-center gap-2">
            <button className="primary" disabled={pairsOpen} onClick={() => void startPairs()}>Try every pair</button>
            {pairsOpen && <button className="secondary" onClick={() => void call('DELETE', `tasks/${pairs!.id}`)}>Stop</button>}
            <span className="text-sm" role="status">
              {inLine(pairs) ??
                (pairs?.progress
                  ? `${pairs.progress.done.toLocaleString('en-US')} of ${pairs.progress.total.toLocaleString('en-US')} done, ${pairs.progress.wrong.toLocaleString('en-US')} went wrong, ${Math.round(pairs.progress.runsPerSecond)} runs per second.${pairs.state === 'stopped' ? ' Stopped.' : timeLeft(pairs.progress)}`
                  : 'Uses the switches above.')}
            </span>
          </div>
          {pairsError && <p role="alert" className="text-sm text-red-800">{pairsError}</p>}
          {pairs?.result && (
            <div className="space-y-2 text-sm">
              <p><strong>{pairs.result.pairs.wrong.toLocaleString('en-US')} of {pairs.result.pairs.cases.toLocaleString('en-US')} pairs went wrong</strong> in {seconds(pairs.result.ms)}. {pairs.result.pairs.asks.toLocaleString('en-US')} stopped safely with a question for a person. {pairs.result.onlyTogether} fail only when both breaks happen.</p>
              <ul className="space-y-1">
                {pairs.result.examples.map((c) => (
                  <li key={c.id} className="break-words"><span className={`rounded border px-1.5 text-xs font-semibold ${LOOK[c.verdict]}`}>{c.verdict}</span> {caseTitle(state, c.id)}</li>
                ))}
              </ul>
            </div>
          )}
        </Section>

        <Section id="compare" title="Compare two exports"><Compare /></Section>

        <Section id="agents" title="For your own flow, and for coding agents">
          <p className="max-w-3xl text-sm text-stone-700">
            <code>npx breaker my.flow.ts --pairs</code> ends with exit code 1 when a case fails, so it can stop a build. <code>npx breaker mcp my.flow.ts</code> gives a coding agent two read-only tools, <code>explore_flow</code> and <code>replay_case</code>. This is the exact text <code>replay_case</code> returned for the worst case when this server started:
          </p>
          {state.agentText ? <pre className="overflow-x-auto rounded-lg bg-stone-900 p-4 text-xs leading-relaxed text-stone-100">{state.agentText}</pre> : <p className="text-sm">The tool is being asked now.</p>}
        </Section>

        <Section id="facts" title="What this shows, and what it does not">
          <ul className="max-w-4xl list-disc space-y-1.5 pl-5 text-sm text-stone-700">
            <li>The invented payment company honours a key for 24 hours, and its search is up to a minute behind. The invented brokerage ignores keys and can be searched by our reference at once. A payout can come back within two banking days.</li>
            <li>The places come from a recorded run: every outside call, commit, message and click. Three breaks at once are not tried, nor faults inside a company beyond these rules.</li>
            <li>The first version is ordinary code: a try, a retry and a status column.</li>
            <li>
              Nothing here is connected to a real company, and nothing here is a claim about one. To compare with what real ones publish:{' '}
              {[
                ['keys for repeats', 'https://docs.stripe.com/api/idempotent_requests'],
                ['message order', 'https://docs.stripe.com/webhooks'],
                ['account statuses', 'https://docs.alpaca.markets/us/docs/accounts-statuses'],
                ['returned bank payments', 'https://plaid.com/resources/ach/ach-return/'],
              ].map(([label, href], i) => (
                <span key={href}>{i > 0 && ', '}<a className="underline underline-offset-2" href={href} target="_blank" rel="noreferrer">{label}</a></span>
              ))}.
            </li>
            <li>Your runs belong to this browser and are removed after an hour. Memory in use when this page was loaded: {state.memoryMb.mb} MB ({state.memoryMb.of}).</li>
          </ul>
        </Section>
      </main>

      {stop && tour !== null && (
        <aside aria-label="Tour" className="fixed inset-x-0 bottom-0 z-20 max-h-[45vh] overflow-y-auto border-t border-stone-300 bg-white p-4 shadow-2xl">
          <div className="mx-auto max-w-[1312px] space-y-2">
            <p className="font-semibold">{tour + 1} of {TOUR.length}: {stop.title}</p>
            <p className="max-w-4xl text-sm">{stop.text}</p>
            <div className="flex flex-wrap gap-2">
              <button className="primary" onClick={stop.go}>{stop.button}</button>
              <button className="secondary" disabled={tour === 0} onClick={() => setTour(tour - 1)}>Previous stop</button>
              <button className="secondary" onClick={() => setTour(tour + 1 < TOUR.length ? tour + 1 : null)}>{tour + 1 < TOUR.length ? 'Next stop' : 'End the tour'}</button>
              <button className="px-2 text-sm underline" onClick={() => setTour(null)}>Close</button>
            </div>
          </div>
        </aside>
      )}
    </>
  );
}
