import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Journal } from "./Journal";
import { NewRun } from "./NewRun";
import { Records } from "./Records";
import { RunTable } from "./RunTable";
import type { Audit, State } from "./types";
import { clock, day, grouped, headline, money } from "./view";

const TABS = ["This run", "Records and policy", "New run", "Check your own run"] as const;
type Tab = (typeof TABS)[number];
export type Act = (path: string, body?: unknown) => Promise<State | null>;

const tabInAddress = (): Tab => TABS.find((t) => slug(t) === location.hash.slice(1)) ?? "This run";
const slug = (t: string) => t.toLowerCase().replaceAll(" ", "-");

const KILLS = [
  { label: "Do not kill it", kill: null },
  { label: "Kill in batch 1, before any call lands", kill: { batch: 1, landed: 0 } },
  { label: "Kill in batch 1, after 1 call landed", kill: { batch: 1, landed: 1 } },
  { label: "Kill in batch 2, after 1 call landed", kill: { batch: 2, landed: 1 } },
  { label: "Kill in batch 2, after all landed", kill: { batch: 2, landed: 3 } },
];

export function App() {
  const [state, setState] = useState<State | null>(null);
  // The tab lives in the address, so Back and reload keep the reader's place.
  const [tab, showTab] = useState<Tab>(tabInAddress);
  const setTab = (t: Tab) => { if (t !== tab) location.hash = slug(t); showTab(t); };
  useEffect(() => {
    const onHash = () => showTab(tabInAddress());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [kill, setKill] = useState(0);
  const [retry, setRetry] = useState<(Audit & { sent: number }) | null>(null);

  const act: Act = useCallback(async (path, body) => {
    setBusy(true);
    setError("");
    setNotice("");
    setRetry(null);
    try {
      const s = await call<State>(path, body);
      let seen: string | null = null;
      try {
        seen = localStorage.getItem("sample");
        localStorage.setItem("sample", s.sample);
      } catch { /* storage can be switched off */ }
      if (seen && seen !== s.sample && path !== "/api/reset") {
        setNotice("The earlier sample was cleared while nobody used it. This is a fresh one.");
      }
      setState(s);
      return s;
    } catch (e) {
      const why = e instanceof Error ? e.message : "The request failed";
      if (why.startsWith("There is no run")) {
        const fresh = await call<State>("/api/state").catch(() => null);
        if (fresh) setState(fresh);
        setNotice("The sample was cleared, so that run is gone. This is a fresh one.");
      } else setError(why);
      return null;
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => void act("/api/state"), [act]);

  if (!state) {
    return <main><p role="status">{error || "Opening the sample run"}</p>
      {error && <button onClick={() => act("/api/state")}>Try again</button>}</main>;
  }

  const { run, now } = state;
  const head = headline(run);
  const q = `?run=${run.id}`;
  const canWork = grouped(run.actions).some((g) => g.key === "worker");
  const pending = run.actions.filter((a) => a.verdict === "reapprove");
  const pendingSum = pending.reduce((t, a) => t + (a.kind === "credit" ? a.current_call?.amount_cents ?? 0 : 0), 0);

  async function showRetry() {
    setBusy(true);
    setError("");
    try {
      setRetry(await call(`/api/runs/${run.id}/plain-retry`));
    } catch (e) {
      setError(e instanceof Error ? e.message : "The request failed");
    } finally {
      setBusy(false);
    }
  }

  async function resume() {
    const s = await act(`/api/runs/${run.id}/resume`, { kill: KILLS[kill].kill });
    if (!s) return;
    setKill(0);
    setNotice(s.exit_code ? `The worker process was killed (exit code ${s.exit_code}).`
      : KILLS[kill].kill ? "The worker finished before it reached that batch, so nothing was killed." : "");
  }

  return (
    <main>
      <header className="top">
        <div>
          <h1>Paused agent resume gate</h1>
          <p>For teams whose AI agents take real actions: what a paused or crashed run may still do, call by call.</p>
        </div>
        <div className="row">
          <span className="clock">Sample clock <b>{clock(now)}</b></span>
          <button disabled={busy} onClick={() => act(`/api/clock${q}`, { minutes: 10 })}>+10 minutes</button>
          <button disabled={busy} onClick={() => act(`/api/clock${q}`, { minutes: 360 })}>+6 hours</button>
          <button disabled={busy} onClick={() => act("/api/reset", {})}>Reset sample data</button>
        </div>
      </header>

      <nav aria-label="Screens">
        {TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}
      </nav>

      <div aria-live="polite">
        {error && <p className="msg bad">{error}</p>}
        {notice && <p className="msg">{notice}</p>}
      </div>

      {tab === "This run" && <>
        <section className={`head ${head.tone}`}>
          <div className="row spread">
            <label>Run <select value={run.id} disabled={busy} onChange={(e) => act(`/api/state?run=${e.target.value}`)}>
              {state.runs.map((r) => <option key={r} value={r}>{r}</option>)}</select></label>
            <span>The agent's job: credit members because the {run.amenity.toLowerCase()} closed {day(run.first_day)} to {day(run.last_day)} ({run.days} days).</span>
          </div>
          <h2 aria-live="polite">{head.title}</h2>
          <p>{head.text}</p>
          <div className="row">
            {run.status === "waiting for approval" || pending.length > 2
              ? <button className="main" disabled={busy || !pending.length} onClick={() => act(`/api/runs/${run.id}/approve`,
                { items: pending.map((a) => ({ id: a.id, digest: a.digest })) })}>
                Approve all {pending.length} ({money(pendingSum)})</button> : null}
            {run.status !== "waiting for approval" && run.status !== "finished" && <>
              <button className="main" disabled={busy || !canWork} onClick={resume}>Resume run</button>
              <button disabled={busy} onClick={showRetry}>Show what a plain retry pays</button>
              <label>Kill the worker <select value={kill} onChange={(e) => setKill(Number(e.target.value))}>
                {KILLS.map((k, i) => <option key={k.label} value={i}>{k.label}</option>)}</select></label>
            </>}
          </div>
          {retry && <div className="retry" role="status">
            <h3>{retry.wrong.length
              ? `A plain retry pays ${retry.wrong.length} members wrong, ${money(retry.over_cents)} too much`
              : "A plain retry happens to pay everyone right here"}</h3>
            <p>Tried on a copy: trust the approved flag, send {retry.sent} calls without a receipt again under new keys.</p>
            {retry.wrong.length > 0 && <div className="scroll"><table className="cards">
              <thead><tr><th>Member</th><th>Would be paid</th><th>Should be paid</th><th>Too much</th></tr></thead>
              <tbody>{retry.wrong.map((w) => <tr key={w.member}><td className="id">{w.member}</td>
                <td data-label="Would be paid">{w.payments.map(money).join(" + ") || "nothing"}</td>
                <td data-label="Should be paid">{money(w.should_cents)}</td>
                <td data-label="Too much"><b>{money(w.over_cents)}</b></td></tr>)}</tbody></table></div>}
          </div>}
        </section>
        <RunTable run={run} busy={busy} act={act} />
        <section>
          <h2>Trace</h2>
          <ol className="trace">{run.events.map((e) =>
            <li key={e.id}><time>{clock(e.at)}</time><b>{e.actor}</b><span>{e.text}</span></li>)}</ol>
        </section>
      </>}
      {tab === "Records and policy" && <Records state={state} busy={busy} act={act} />}
      {tab === "New run" && <NewRun state={state} busy={busy} act={act} done={() => setTab("This run")} />}
      {tab === "Check your own run" && <Journal key={run.id} run={run.id} />}
      <footer>All members, dues and systems here are invented. Your browser has its own copy of the sample.</footer>
    </main>
  );
}
