import { useCallback, useEffect, useRef, useState } from "react";
import { me, read, send } from "./api";
import { OwnCode } from "./OwnCode";
import { FindingItem, Grid, Plans, Predicted, Processes, Prose, Scroll, Source, Terraform } from "./parts";
import { Tour, type Target } from "./Tour";
import type { PlanSearch, Row, Sample, State } from "./types";
import { costLine, findingFor, mark, moveLine, nextStep, percent, statusLine, tone } from "./view";

export const TABS = {
  why: "Why these and not those?", plan: "Slice plan", stays: "What the cut does not fix",
  cost: "What the cut costs", code: "Shared fate in the code", own: "Check your own code",
};
export type Tab = keyof typeof TABS;

const tabInAddress = (): Tab => {
  const key = window.location.hash.slice(1);
  return key in TABS ? (key as Tab) : "why";
};

const BREAKS: Record<string, string> = {
  signin: "The text sender gets slow.", therapists: "The places service gets slow.",
  appointments: "A migration waits behind a long report.", notes: "The language model gets slow.",
  claims: "The insurer gets slow.", payouts: "The bank gets slow.",
};

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [sample, setSample] = useState<Sample | null>(null);
  const [plan, setPlan] = useState<PlanSearch | null>(null);
  const [offline, setOffline] = useState(false);
  const [refused, setRefused] = useState("");
  const [tab, setTabState] = useState<Tab>(tabInAddress);
  const [sending, setSending] = useState(false);
  const [view, setView] = useState<"one" | "slices" | null>(null);
  const [limited, setLimited] = useState(false);
  const [tour, setTour] = useState<number | null>(null);
  const tabs = useRef<HTMLDivElement>(null);
  const grid = useRef<HTMLElement>(null);

  const setTab = useCallback((key: Tab) => {
    if (tabInAddress() !== key) window.history.pushState(null, "", `#${key}`);
    setTabState(key);
  }, []);
  useEffect(() => {
    const back = () => setTabState(tabInAddress());
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const look = useCallback(() => read<State>("state").then((s) => { setState(s); setOffline(false); }, () => setOffline(true)), []);
  useEffect(() => {
    let timer = 0, alive = true;
    const loop = () => look().finally(() => { if (alive) timer = window.setTimeout(loop, document.hidden ? 5000 : 700); });
    loop();
    return () => { alive = false; window.clearTimeout(timer); };
  }, [look]);
  useEffect(() => {
    if (!sample) read<Sample>("sample").then(setSample, () => undefined);
  }, [sample, offline]);
  const rowsOfOne = state && Object.values(state.grids.one).map((r) => r.at).join();
  useEffect(() => { read<PlanSearch>("plan").then(setPlan, () => undefined); }, [rowsOfOne, offline]);
  const layoutNow = state?.layout;
  useEffect(() => setView(null), [layoutNow]);
  const running = !!state?.task;
  useEffect(() => { if (!running) setRefused(""); }, [running]);

  const go = useCallback((target: Target) => {
    if (target.tab) {
      setTab(target.tab);
      tabs.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (target.top) window.scrollTo({ top: 0, behavior: "smooth" });
  }, [setTab]);

  if (!state || !sample) return <main><h1>One slow insurer. What else goes down?</h1><p>{offline ? "The server does not answer. Trying again." : "Loading…"}</p></main>;

  const busy = state.status !== "ready" || !!state.task || offline || sending;
  const run = (path: string, body: object = {}) => {
    if (sending) return;
    setRefused("");
    setSending(true);
    send(path, body).then(look, (e: Error) => setRefused(e.message)).finally(() => setSending(false));
  };
  // On a phone the row that fills is below the buttons.
  const showGrid = () => { setView(null); if (window.innerWidth <= 600) grid.current?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  const breakArea = (area: string) => { showGrid(); run("break", { area }); };
  const shown = view ?? state.layout;
  const area = state.live?.area ?? state.last?.area ?? "claims";
  const finding = findingFor(sample.check.scan.findings, area);
  const last = state.last;
  const names = state.areas;
  const cut = state.layout === "slices";
  const next = tour === null ? nextStep(state) : null;

  return (
    <main>
      <header>
        <h1>One slow insurer. What else goes down?</h1>
        <p className="sub">For teams who run one big FastAPI service. Six parts of one are running here under steady traffic. Break one: see which others fail with it, the line that did it, and how to contain it.</p>
      </header>

      <div className={`status${state.task ? " active" : ""}`} role="status">
        <span className="badge">{cut ? `${state.slices.length} slices` : "One service"}, {state.workers.length} processes</span>
        <span>{offline ? "The server does not answer. Trying again." : statusLine(state, me)}</span>
      </div>
      {(refused || state.error) && <p className="error" role="alert">{refused || state.error}</p>}

      <div className="actions">
        <button className="primary" data-tour="claims" disabled={busy} onClick={() => breakArea("claims")}>Break claims</button>
        <button disabled={busy} onClick={() => { showGrid(); run("grid"); }}>Measure the whole grid</button>
        <button onClick={() => setTour(0)}>3-minute tour</button>
        <button className="quietbutton" disabled={busy} onClick={() => run("reset")}>Reset sample data</button>
      </div>

      <div className="first">
        <section className="card" ref={grid}>
          <div className="switch" role="group" aria-label="Which layout">
            <button aria-pressed={shown === "one"} onClick={() => setView("one")}>One service</button>
            <button aria-pressed={shown === "slices"} onClick={() => setView("slices")}>After the cut</button>
          </div>
          {next && <p className="next">{next.text} {next.tab && <button className="link" onClick={() => go({ tab: next.tab })}>{next.press}</button>}</p>}
          <Grid state={state} sample={sample} layout={shown} busy={busy} onBreak={breakArea} />
          <p className="legend">
            <span className="chip good">✓ 95% or more</span><span className="chip warn">! 50 to 94%</span><span className="chip bad">✕ under 50%</span>
            <span>≠ code: the scan of the code predicted something else, by 25 points or more</span>
          </p>
          <p className="quiet">Each box is counted from real requests in this container. A pool needs time to fill, so the first 6 seconds of a break do not count. Press the name of a part to break it for 20 seconds.</p>
        </section>

        <section className="card">
          <h2>{names[area]}: {BREAKS[area]}</h2>
          {finding ? <>
            <p className="lead"><Prose text={finding.message} /></p>
            <Source text={sample.files[finding.file]} line={finding.line} />
          </> : <p className="lead">The scan found nothing in this part that uses up something the others need. Its own routes wait, up to their time limit.</p>}
          {last && last.area === area && last.limits.length > 0 &&
            <p>Limits in the order they were reached: {last.limits.map((l) => `${l.what} after ${l.after} s`).join(", ")}.</p>}
          <h3>The {state.workers.length} processes now</h3>
          <Processes state={state} />
        </section>
      </div>

      <div className="tabs" role="tablist" ref={tabs}>
        {(Object.keys(TABS) as Tab[]).map((key) => (
          <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{TABS[key]}</button>
        ))}
      </div>

      <div className="card" role="tabpanel">
        {tab === "why" && <Why row={last} sample={sample} names={names} />}

        {tab === "plan" && <section>
          <h2>Slice plan</h2>
          <p>A slice is the same code and the same image, started as a service of its own that gets only some of the paths. The totals stay fixed: 4 processes, 20 database connections.</p>
          {plan && <>
            <p className="quiet">{plan.measured_rows?.length ?? 0} of 6 rows of the grid are measured and used here. The others come from the code.</p>
            <Plans plan={plan} names={names} action={(i) => cut ? null : (
              <button className={i ? "" : "primary"} data-tour={i ? undefined : "cut"} disabled={busy} onClick={() => run("cut", { plan: i })}>{i ? `Cut with plan ${i + 1}` : "Cut into slices"}</button>
            )} />
          </>}
          <div className="actions">
            {cut ? <button className="primary" disabled={busy} onClick={() => run("put-back")}>Put it back into one service</button>
              : <button disabled={busy} onClick={() => run("cut", { unhealthy: true })}>Try a cut whose new process never gets healthy</button>}
          </div>
          {state.move && <p className="move"><b className={state.move.failed ? "bad" : "good"}>{state.move.failed}</b><span>{state.move.refused && "requests failed. "}{moveLine(state.move)}</span></p>}
          <p className="quiet">Here a new process is a copy of one that has loaded the code already, so it is ready faster than a container in a cluster.</p>
          <Terraform text={sample.check.terraform} />
        </section>}

        {tab === "stays" && <section>
          <h2>What the cut does not fix</h2>
          <p>The database is still shared. A migration on the appointments table needs a short lock. Behind one long report it has to wait, and every later query on the table waits behind it, in every slice.</p>
          <div className="actions">
            <button data-tour="limit" aria-pressed={limited} onClick={() => setLimited(!limited)}>{limited ? "Take the time limit away" : "Give the migration a time limit"}</button>
            <button className="primary" data-tour="migration" disabled={busy} onClick={() => run("migration", { limited })}>Run the migration</button>
            <span>{limited ? "lock_timeout is 400 ms, then it tries again after 2 s" : "No time limit is set"}</span>
          </div>
          <div className="two">
            {(["without", "with"] as const).map((key) => <Migration key={key} title={key === "with" ? "With a time limit" : "Without a time limit"} state={state} live={state.live?.area === "appointments" && state.live.limited === (key === "with") ? state.live : null} row={state.migrations[key]} />)}
          </div>
        </section>}

        {tab === "cost" && <section>
          <h2>What the cut costs</h2>
          <p>Nothing is broken here. It is payday: {state.rush_rate} more payout requests a second for 9 seconds, once in each layout. One service can lend Payouts all 20 connections. The slice has 5.</p>
          <div className="actions"><button className="primary" data-tour="rush" disabled={busy} onClick={() => run("rush")}>Measure the rush in both layouts</button></div>
          {state.costs.one || state.costs.slices ? <>
            <Scroll><table className="plain">
              <thead><tr><th>Payouts under the rush</th><th>Half answered within</th><th>99% answered within</th><th>In time</th><th>Requests</th></tr></thead>
              <tbody>{(["one", "slices"] as const).map((key) => {
                const box = state.costs[key]?.boxes.payouts;
                return <tr key={key}><th>{key === "one" ? "One service" : "After the cut"}</th><td>{box?.p50 != null ? `${Math.round(box.p50)} ms` : "–"}</td><td>{box?.p99 != null ? `${Math.round(box.p99)} ms` : "–"}</td><td>{percent(box?.share)}</td><td>{box?.sent ?? "–"}</td></tr>;
              })}</tbody>
            </table></Scroll>
            {state.costs.one && state.costs.slices && <p className="lead">{costLine(state.costs.one, state.costs.slices, "Payouts")}</p>}
          </> : <p className="quiet">Not measured yet. It takes about 25 seconds and ends in the layout it started from.</p>}
        </section>}

        {tab === "code" && <section>
          <h2>Shared fate in the code</h2>
          <p>This is what the scan predicts for the sample service without running it, {cut ? "after the cut" : "for one service"}. It looks one step ahead: which routes need the thing a fault uses up. The grid above is measured. A box marked ≠ there is where this step was not enough.</p>
          <Predicted grid={sample.check.fate.grid} areas={Object.keys(names)} names={names} slices={cut ? state.slices.map((s) => s.areas) : []} />
          <h3>Findings</h3>
          <p>{percent(sample.check.scan.share_followed)} of the calls inside the project were followed, {sample.check.scan.unfollowed.length} could not be.</p>
          <ul className="findings">{sample.check.scan.findings.map((f) => <FindingItem key={f.rule + f.file + f.line} finding={f} rules={sample.check.rules} />)}</ul>
        </section>}

        {tab === "own" && <OwnCode sample={sample} />}
      </div>

      <footer>
        <p>The lab is 4 processes on one machine. It does not stand for a cloud. The insurer, the bank, the language model, the text sender and the places service are small local servers with a “slow” switch. The service and its rows are invented: ids and times only. All visitors share this lab. After 5 minutes without a visitor it goes back to one service and forgets its measurements. <a href="/metrics">Metrics</a></p>
      </footer>
      {tour !== null && <Tour step={tour} state={state} limited={limited} go={go} onStep={setTour} />}
    </main>
  );
}

function Why({ row, sample, names }: { row: Row | null; sample: Sample; names: Record<string, string> }) {
  if (!row) return <section><h2>Why these and not those?</h2><p>Break a part first. Then every route is listed here with what it needs and how it did.</p></section>;
  const routes = sample.check.scan.routes.map((r) => ({ ...r, name: `${r.method} ${r.path}` })).filter((r) => row.routes[r.name]);
  routes.sort((a, b) => (row.routes[a.name].share ?? 0) - (row.routes[b.name].share ?? 0));
  const first = row.limits[0]?.what;
  const why = first === "event loop" ? "The event loop was blocked first. Every route of that process needs it, `async def` or not."
    : first === "threads" ? "The threads ran out first. Plain `def` routes wait for a thread. `async def` routes run on the event loop and do not."
      : first === "database connections" ? "The database connections ran out first. Routes that make no query go on, until the waiting ones have taken the threads as well."
        : "No shared limit was reached. Only routes that wait for the slow system itself were late.";
  return (
    <section>
      <h2>Why these and not those?</h2>
      <p>Last break: <b>{names[row.area]}</b>, {row.layout === "one" ? "one service" : "after the cut"}. <Prose text={why} /></p>
      <Scroll>
        <table className="plain">
          <thead><tr><th>Route</th><th>In time</th><th>Runs as</th><th>Needs</th></tr></thead>
          <tbody>
            {routes.map((r) => {
              const got = row.routes[r.name];
              const t = tone(got.share);
              return (
                <tr key={r.name}>
                  <td><code>{r.name}</code></td>
                  <td><span className={`chip ${t}`}>{mark[t]} {percent(got.share)}</span> <small>{got.good} of {got.sent}</small></td>
                  <td>{r.is_async ? "async def" : "def"}</td>
                  <td>{["event loop", r.uses_thread && "a thread", r.uses_db && "a connection", ...r.tables.map((x) => `table ${x}`), ...r.hosts.map((h) => h.replace(".internal", ""))].filter(Boolean).join(", ")}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Scroll>
    </section>
  );
}

function Migration({ title, state, row, live }: { title: string; state: State; row?: Row; live: State["live"] }) {
  const boxes = (live ?? row)?.boxes;
  const lines = (live ?? row)?.lines ?? [];
  return (
    <article className="run">
      <h3>{title}</h3>
      {!boxes ? <p className="quiet">Not run yet.</p> : <>
        <ul className="shares">{Object.entries(state.areas).map(([area, name]) => {
          const t = tone(boxes[area].share);
          return <li key={area}><span>{name}</span><span className={`chip ${t}`}>{mark[t]} {percent(boxes[area].share)}</span></li>;
        })}</ul>
        <p className="quiet">{live ? "Running now" : row!.layout === "one" ? "Run as one service" : "Run after the cut"}. Share of requests answered within one second.</p>
        <ol className="log">{lines.map((l, i) => <li key={i}><em>{l.at.toFixed(1)} s</em> {i ? "The migration " : ""}{i ? l.text : l.text[0].toUpperCase() + l.text.slice(1)}</li>)}</ol>
      </>}
    </article>
  );
}
