import { useCallback, useEffect, useRef, useState } from "react";
import { evaluate, loadAsks } from "./api";
import { NewCase } from "./NewCase";
import { OwnLog } from "./OwnLog";
import { Copy, Decision, Examples, Load, Score, StopList, WorkTable } from "./parts";
import type { Ask, Result } from "./types";
import { fromQuery, NUMBER_FIELDS, openLabel, replayLabel, startPage, toQuery, weekNames, type Page } from "./view";

const capital = (s: string) => s.replace(/^./, (c) => c.toUpperCase());

export function App() {
  const [asks, setAsks] = useState<Ask[]>([]);
  const [page, setPage] = useState<Page | null>(null);
  // A sent log is known by a number. The history entry keeps the number, so Back and Forward find the log again.
  const logs = useRef(new Map<number, string>());
  const [logId, setLogId] = useState<number | null>(null);
  const log = logId === null ? null : logs.current.get(logId) ?? null;
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const settle = useRef(true); // the next change replaces the history entry in place of adding one

  useEffect(() => {
    loadAsks().then((list) => { setAsks(list); setPage((p) => p ?? fromQuery(location.search, list)); setError(""); })
      .catch((e: Error) => { setError(e.message); setBusy(false); });
  }, [attempt]);

  useEffect(() => {
    if (!asks.length) return;
    const back = () => {
      const id = history.state?.log;
      settle.current = true;
      setLogId(logs.current.has(id) ? id : null); setPage(fromQuery(location.search, asks));
    };
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, [asks]);

  useEffect(() => {
    if (!page) return;
    if (settle.current) history.replaceState({ log: logId }, "", toQuery(page));
    else if (toQuery(page) !== location.search || logId !== (history.state?.log ?? null)) history.pushState({ log: logId }, "", toQuery(page));
    settle.current = false;
    const stop = new AbortController();
    setBusy(true);
    const wait = setTimeout(() => {
      evaluate(page.ask, { settings: { ...page.numbers, stops: page.stops }, opened: page.opened, log }, stop.signal)
        .then((r) => { setResult(r); setError(""); setBusy(false); })
        .catch((e: Error) => { if (!stop.signal.aborted) { setError(e.message); setBusy(false); } });
    }, 120);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [page, logId, attempt]);

  const change = useCallback((part: Partial<Page>) => setPage((p) => p && { ...p, ...part }), []);

  if (!page || !result) {
    return (
      <main className="mx-auto max-w-6xl p-6">
        <h1 className="text-2xl font-bold">Hire or build</h1>
        {error ? <Fault text={error} onRetry={() => setAttempt((n) => n + 1)} onReset={asks.length ? () => setPage(startPage(asks[0].id)) : undefined} /> : <p className="mt-3">Reading the case logs.</p>}
      </main>
    );
  }

  const ask = asks.find((a) => a.id === page.ask)!;
  const stale = result.ask !== ask.id;
  const toggle = (key: string) => change({ stops: page.stops.includes(key) ? page.stops.filter((k) => k !== key) : [...page.stops, key] });
  const setNumber = (key: string, value: string) => { settle.current = true; change({ numbers: { ...page.numbers, [key]: value } }); };
  const numberOf = (key: string) => page.numbers[key] ?? ask.defaults[key];
  const helpful = result.stops.filter((s) => s.catches > 0 && !s.on).map((s) => s.key);
  const aside = weekNames(result.weeks.aside);

  const show = (id: number | null, next: Page) => { setLogId(id); setPage(next); scrollTo({ top: 0 }); };

  async function useLog(text: string, signal: AbortSignal) {
    const next = { ...startPage(ask.id), numbers: page!.numbers };
    await evaluate(ask.id, { settings: next.numbers, log: text }, signal);
    const id = Date.now();
    logs.current.set(id, text);
    show(id, next);
  }

  function replay() {
    change({ replayed: true });
    document.getElementById("replay")?.scrollIntoView({ behavior: "smooth" });
  }

  function saveNote() {
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([result!.note], { type: "text/markdown" })), download: `${ask.id}-decision.md` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3">
          <p className="font-bold">Hire or build</p>
          <nav aria-label="Requests for people" className="order-last flex w-full flex-wrap gap-2 sm:order-none sm:w-auto">
            {asks.map((a) => (
              <button key={a.id} aria-current={a.id === ask.id ? "page" : undefined} onClick={() => show(null, startPage(a.id))}
                className={`min-h-11 cursor-pointer rounded-md px-2 text-sm sm:px-3 sm:text-base ${a.id === ask.id ? "bg-pine-pale font-semibold text-pine" : "text-soft hover:bg-paper"}`}>
                {a.team}
              </button>
            ))}
          </nav>
          <button className="btn-quiet ml-auto" onClick={() => show(null, startPage(ask.id))}>Reset sample data</button>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 pb-16 lg:grid lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-x-10">
        <div className="pt-8 pb-6 lg:col-start-1">
          <h1 className="max-w-3xl text-3xl leading-tight font-bold sm:text-4xl">{ask.team} wants {ask.people_asked} more {ask.role}. Would a tool do?</h1>
          <p className="mt-3 max-w-2xl text-lg text-soft">For a hiring committee. Before a role opens, replay the tool on cases people already closed. See what it gets wrong, how many hours really come back, and whether that is enough.</p>
          <p className="mt-3 max-w-2xl"><b>The team lead says:</b> <q>{ask.quote}</q></p>
          {!stale && <Load result={result} ask={ask} />}
          {!stale && !page.replayed && <button className="btn mt-5" onClick={replay}>{replayLabel(ask.tool_name, result.weeks.tuning)}</button>}
        </div>

        <aside className="lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:pt-8">
          <div className="lg:sticky lg:top-6">
            {error && <Fault text={error} onRetry={() => setAttempt((n) => n + 1)} />}
            <div className={busy || error ? "opacity-60" : ""}><Decision result={result} replayed={page.replayed} ask={ask} /></div>
            {!stale && <p className="mt-3 text-sm text-soft">{log === null
              ? `From ${result.workload.cases.toLocaleString("en-US")} invented closed cases, ${weekNames([...result.weeks.tuning, ...result.weeks.aside])}.`
              : `From your own log: ${result.workload.cases.toLocaleString("en-US")} cases. Set your team size under Change the numbers. A reload brings the sample back.`}</p>}
          </div>
        </aside>

        {/* Until the new team has its answer, the old team's numbers stay out of sight. */}
        <div className={`min-w-0 lg:col-start-1 ${stale ? "hidden" : ""}`}>
          <section className="step">
            <h2>1. Where the hours go</h2>
            <WorkTable result={result} ask={ask} />
          </section>

          <section className="step" id="replay">
            <h2>2. Replay the {ask.tool_name} on {weekNames(result.weeks.tuning)}</h2>
            <p className="max-w-2xl"><b>The rule:</b> {ask.rule}</p>
            {!page.replayed ? <button className="btn mt-4" onClick={replay}>Replay it</button> : (
              <>
                <Score part={result.tuning} weeks={result.weeks.tuning} />
                <h3 className="mt-6 font-bold">When should it stop and hand the case to a person?</h3>
                <p className="mb-3 text-sm text-soft">Counted against the bare rule, on {weekNames(page.opened ? [...result.weeks.tuning, ...result.weeks.aside] : result.weeks.tuning)}. One case can match two stops.</p>
                <StopList stops={result.stops} onToggle={toggle} />
                <div className="mt-4 flex flex-wrap items-end gap-3">
                  {helpful.length > 0 && <button className={page.opened ? "btn-quiet" : "btn"} onClick={() => change({ stops: [...page.stops, ...helpful] })}>Turn on every stop that catches something</button>}
                  <label className="text-sm font-semibold">Highest amount it may handle, $
                    <input className="field mt-1 font-normal" inputMode="decimal" value={numberOf("limit")} onChange={(e) => setNumber("limit", e.target.value)} />
                  </label>
                </div>
                {error && <p role="alert" className="mt-3 rounded-md bg-rust-pale p-3 lg:hidden">{error}</p>}
                <Examples examples={result.tuning.examples} total={result.tuning.different} ask={ask} stops={page.stops} onTurnOn={toggle} />
              </>
            )}
          </section>

          {page.replayed && (
            <section className="step">
              <h2>3. Test it on {aside === "no weeks" ? "weeks it has not seen" : aside}</h2>
              {aside === "no weeks" ? <p>This log covers one week, so nothing can be kept aside. Add weeks to test the rule.</p>
                : !result.aside ? (
                  <>
                    <p className="max-w-2xl">The rule and its stops were chosen while looking at {weekNames(result.weeks.tuning)}. {capital(aside)} {result.weeks.aside.length > 1 ? "were" : "was"} kept aside. You can use {result.weeks.aside.length > 1 ? "them" : "it"} as a test once: change the rule afterwards and it no longer counts.</p>
                    <button className="btn mt-4" disabled={busy || !!error} onClick={() => change({ opened: result.signature })}>{openLabel(result.weeks.aside)}</button>
                  </>
                ) : (
                  <>
                    {result.spent && <p className="max-w-2xl rounded-md bg-gold-pale p-3"><b>No longer a test.</b> You changed the rule after opening {aside}. The numbers below fit cases you have seen.</p>}
                    <Score part={result.aside} weeks={result.weeks.aside} />
                    <Examples examples={result.aside.examples} total={result.aside.different} ask={ask} stops={page.stops} onTurnOn={toggle} />
                  </>
                )}
            </section>
          )}

          {page.replayed && (
            <section className="step">
              <h2>4. Take the decision with you</h2>
              <div className="mb-4 lg:hidden"><Decision result={result} replayed ask={ask} /></div>
              <p className="max-w-2xl">A one page note for the hiring committee: the load, the replay, the decision, and when to switch the tool off.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <button className="btn" disabled={busy || !!error} onClick={saveNote}>Download the note</button>
                {log === null && <Copy text={() => location.href}>Copy a link to this page</Copy>}
              </div>
              <details className="mt-2"><summary>Read the note</summary><pre className="rounded-md bg-white p-4 text-sm whitespace-pre-wrap">{result.note}</pre></details>
            </section>
          )}

          <section className="step">
            <h2>Change the numbers</h2>
            <p className="max-w-2xl">These are assumptions, not measurements. The decision changes with them.</p>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              {NUMBER_FIELDS.map((f) => (
                <label key={f.key} className="flex flex-col justify-end text-sm font-semibold">{f.label}
                  <input className="field mt-1 font-normal" type="number" min={0} step={f.step} value={numberOf(f.key)} onChange={(e) => setNumber(f.key, e.target.value)} />
                </label>
              ))}
            </div>
            {error && <p role="alert" className="mt-3 rounded-md bg-rust-pale p-3 lg:hidden">{error}</p>}
            <p className="mt-2 text-sm text-soft">Building and upkeep are priced at $90 an engineer hour.</p>
          </section>

          <section className="step">
            <h2>Try one new case</h2>
            <NewCase key={ask.id} ask={ask} settings={{ ...page.numbers, stops: page.stops }} />
          </section>

          <section className="step">
            <h2>Use your own log</h2>
            <OwnLog key={ask.id} ask={ask} inUse={log !== null} onUse={useLog} onBack={() => show(null, startPage(ask.id))} />
          </section>
        </div>
      </main>
    </>
  );
}

function Fault({ text, onRetry, onReset }: { text: string; onRetry: () => void; onReset?: () => void }) {
  return (
    <div role="alert" className="my-3 rounded-md bg-rust-pale p-3">
      <p><b>That did not work.</b> {text}</p>
      <button className="mt-1 min-h-11 cursor-pointer font-semibold text-rust underline" onClick={onRetry}>Try again</button>
      {onReset && <button className="mt-1 ml-5 min-h-11 cursor-pointer font-semibold text-rust underline" onClick={onReset}>Start with the sample data</button>}
    </div>
  );
}
