import { useCallback, useEffect, useRef, useState } from "react";
import { Editor } from "./Editor";
import { changes, count, num, usd } from "./fmt";
import { Grid } from "./Grid";
import { Num } from "./Num";
import type { LaunchRow, Note, Result, Scenario, View } from "./types";

interface State { scenario: Scenario; order: string[]; hold: boolean }
const KEY = "launch-load-desk-1";
const TONE: Record<string, string> = { Go: "good", Hold: "wait", "Late build": "wait", "Small start": "wait", "Not this half": "bad", Overload: "bad", Later: "wait" };

class Failed extends Error {
  /** True when the server turned the numbers down, false when it could not be reached or broke. */
  constructor(text: string, readonly refused = false) { super(text); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(45000) } : { signal: AbortSignal.timeout(45000) });
  } catch {
    throw new Failed("The server did not answer. Your numbers are still on this page. Try again in a moment.");
  }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Failed(d?.error ?? "The server could not answer. Try again in a moment.", r.status === 422);
  return d as T;
}

function Verdict({ r, view }: { r: Result; view: View }) {
  const gap = r.today.net - view.net;
  const later = view.launches.filter((l) => l.weeks_late > 0 && l.live).length;
  const never = view.launches.filter((l) => l.weeks_late > 0 && !l.live && !l.small_running).length;
  const part = view.launches.filter((l) => l.small_running && !l.live).length;
  const over = view.first_over;
  return (
    <div className={view.late || view.legal_weeks ? "verdict bad" : "verdict good"} role="status">
      <p className="big">{view.late ? <>{num(view.late)} prescriptions would be late</> : <>No prescription is late</>}
        {view.legal_weeks > 0 && <>, and a legal date is missed by {count(view.legal_weeks, "week")}</>}</p>
      <p>
        {over && <><b>{over.step}</b> passes its limit in the week of {over.week}. The longest wait is {count(view.longest_wait_days, "day")}. </>}
        Launches that start on the promised date: {view.on_time} of {view.launches.length}{later > 0 && `, ${later} later`}{part > 0 && `, ${part} with a small start only`}{never > 0 && `, ${never} not in this half`}.
      </p>
      {view.hold && r.today.late > view.late && <p>
        {gap > 0 ? <>This plan earns <b>{usd(gap)}</b> less than today's list over 26 weeks. That is the price of {num(r.today.late - view.late)} prescriptions
          on time, {usd(Math.round(gap / (r.today.late - view.late)))} each.</>
          : <>This plan earns <b>{usd(-gap)}</b> more than today's list over 26 weeks, with {num(r.today.late - view.late)} fewer prescriptions late.</>}</p>}
    </div>
  );
}

function Sums({ r, view, s }: { r: Result; view: View; s: Scenario }) {
  const both = view.hold ? [r.today, view] : [view];
  const row = (label: string, pick: (v: View) => number) => <tr><td>{label}</td>{both.map((v, i) => <td key={i}>{usd(pick(v))}</td>)}</tr>;
  return (
    <details className="sums">
      <summary>How these numbers are worked out</summary>
      <table>
        <thead><tr><th>Over 26 weeks</th><th>Today's list</th>{view.hold && <th>This plan</th>}</tr></thead>
        <tbody>
          {row("Margin on the launches' prescriptions", (v) => v.margin)}
          {row("Cost of late launches", (v) => -v.delay_cost)}
          {row(`Cost of late prescriptions, ${usd(s.late_cost)} each`, (v) => -v.late_cost)}
          {row("Earned", (v) => v.net)}
        </tbody>
      </table>
      <p>A prescription is late when a step cannot finish it in the week it arrives. First come, first served. Each week only the step with the
        most late prescriptions counts, so the total is a low estimate. Margins, costs and limits are under "Use your own numbers".</p>
    </details>
  );
}

export function App() {
  const [st, setSt] = useState<State | null>(null);
  const [r, setR] = useState<Result | null>(null);
  /** The numbers the result on screen was worked out from; the editor can be ahead of it. */
  const [shown, setShown] = useState<State | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [stale, setStale] = useState(false);
  const [refused, setRefused] = useState(false);
  const [diff, setDiff] = useState<{ title: string; lines: string[] } | null>(null);
  const [replan, setReplan] = useState(false);
  const [note, setNote] = useState<Note | null>(null);
  const [copied, setCopied] = useState("");
  const turn = useRef(0);
  const last = useRef<View | null>(null);
  /** Set by buttons far down the page, whose result shows at the top. */
  const jump = useRef(false);
  const changed = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (diff && jump.current) changed.current?.scrollIntoView({ block: "center" });
    jump.current = false;
  }, [diff]);

  const show = useCallback((next: State, got: Result, title: string) => {
    setDiff(title && last.current ? { title, lines: changes(last.current, got.plan) } : null);
    last.current = got.plan;
    setR(got);
    setShown(next);
    setNote(null);
    setCopied("");
    setStale(false);
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private window: the plan lasts until the tab closes */ }
  }, []);

  /** Shows the new numbers at once and works out the plan; a newer change makes an older answer void. */
  const update = useCallback(async (next: State, title: string) => {
    const mine = ++turn.current;
    setSt(next);
    setBusy("plan");
    setError("");
    try {
      const got = await call<Result>("/api/plan", next);
      if (mine === turn.current) show(next, got, title);
    } catch (e) {
      if (mine === turn.current) { setError((e as Error).message); setRefused(e instanceof Failed && e.refused); setStale(true); }
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, [show]);

  const reset = useCallback(async (title: string) => {
    setBusy("plan");
    setError("");
    setReplan(false);
    try {
      const scenario = await call<Scenario>("/api/sample");
      await update({ scenario, order: scenario.items.map((i) => i.id), hold: false }, title);
    } catch (e) {
      setError((e as Error).message);
      setBusy("");
    }
  }, [update]);

  /** Opens the visitor's own plan. Only a plan the server turns down is replaced by the sample, not one it could not read. */
  const open = useCallback(async () => {
    let kept: State | null = null;
    try { kept = JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { /* unreadable: start from the sample */ }
    if (!kept?.scenario?.items || !Array.isArray(kept.order)) { void reset(""); return; }
    const mine = ++turn.current;
    setError("");
    try {
      const got = await call<Result>("/api/plan", kept);
      if (mine === turn.current) { setSt(kept); show(kept, got, ""); }
    } catch (e) {
      if (mine !== turn.current) return;
      if (e instanceof Failed && e.refused) void reset("");
      else setError("The server did not answer. Your numbers are still in this browser.");
    }
  }, [reset, show]);

  useEffect(() => { void open(); }, [open]);

  if (!st || !r || !shown) return (
    <main><h1>Which launch dates can the pharmacy platform carry?</h1>
      {error ? <p className="error">{error} <button onClick={() => void open()}>Try again</button></p> : <p>Working out the plan…</p>}</main>);

  const s = shown.scenario;
  const locked = !!busy || stale;
  const view = r.plan;
  const listed = s.items.map((i) => i.id);
  const letters = Object.fromEntries(s.items.filter((i) => i.kind === "launch").map((i, n) => [i.id, String.fromCharCode(65 + n)]));
  const items = Object.fromEntries(s.items.map((i) => [i.id, i]));
  const idle = new Set(view.can_wait.map((x) => x.id));
  const work = Object.fromEntries(view.work.map((x) => [x.id, x]));

  const edit = (scenario: Scenario, title = "Your change") => {
    const ids = scenario.items.map((i) => i.id);
    const order = [...st.order.filter((i) => ids.includes(i)), ...ids.filter((i) => !st.order.includes(i))];
    setReplan(st.hold);
    void update({ scenario, order: st.hold ? order : ids, hold: st.hold }, title);
  };
  const find = async () => {
    const mine = ++turn.current;
    setBusy("search");
    setError("");
    try {
      const got = await call<Result>("/api/search", { scenario: st.scenario });
      if (mine !== turn.current) return;
      const next = { scenario: st.scenario, order: got.plan.order, hold: true };
      setSt(next);
      setReplan(false);
      show(next, got, `New plan, the best of ${count(got.tried ?? 0, "order")} tried`);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  };
  const small = (l: LaunchRow) => edit({ ...st.scenario, items: st.scenario.items.map((i) => (i.id === l.id ? { ...i, small_start: !i.small_start } : i)) },
    l.small_start ? `${l.name}: small start taken back` : `${l.name}: small start taken`);
  const move = (at: number, by: number) => {
    const order = [...st.order];
    [order[at], order[at + by]] = [order[at + by], order[at]];
    setReplan(st.hold);
    if (st.hold) void update({ ...st, order }, `${items[order[at + by]].name} moved ${by < 0 ? "up" : "down"}`);
    else void update({ scenario: { ...st.scenario, items: order.map((i) => items[i]) }, order, hold: false }, `${items[order[at + by]].name} moved ${by < 0 ? "up" : "down"}`);
  };
  const tested = (id: string, pct: number | null) =>
    edit({ ...st.scenario, items: st.scenario.items.map((i) => (i.id === id ? { ...i, tested_pct: pct } : i)) },
      pct === null ? `${items[id].name}: test result removed` : `${items[id].name}: test result ${pct}% of expected`);
  const writeNote = async () => {
    const mine = turn.current;
    setBusy("note");
    setError("");
    setCopied("");
    try {
      const got = await call<Note>("/api/note", st);
      if (mine === turn.current) setNote(got);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  };
  const undo = () => { turn.current++; setSt(shown); setStale(false); setError(""); };
  const problem = error && <p className="error" role="alert">{error}{stale && <> The plan on this page is from before this change.{" "}
    {!refused && <button onClick={() => void update(st, "Your change")}>Try again</button>} <button onClick={undo}>Undo this change</button></>}</p>;
  const copy = async () => {
    try { await navigator.clipboard.writeText(note!.text); setCopied("Copied."); }
    catch { setCopied("This browser does not allow copying. Select the text instead."); }
  };

  return (
    <main aria-busy={!!busy}>
      <header>
        <p className="kicker">Pharmacy launch load desk</p>
        <h1>Which launch dates can the pharmacy platform carry?</h1>
        <p className="lead">For the technology lead of a mail-order pharmacy. Your teams build partner launches, platform fixes and legal work from one list.
          Each launch adds prescriptions, and a step that passes its limit makes patients wait.</p>
      </header>

      <div className="bar">
        <button className="primary" disabled={locked} onClick={() => void find()}>{busy === "search" ? "Trying orders…" : "Find a plan that holds"}</button>
        {(shown.hold || shown.order.join() !== listed.join()) &&
          <button disabled={locked} onClick={() => { setReplan(false); void update({ scenario: s, order: listed, hold: false }, "Back to today's list"); }}>Show today's list</button>}
        <button disabled={!!busy} onClick={() => void reset("Sample data is back")}>Reset sample data</button>
        <span className="mode">{shown.hold ? "You see: a plan that holds launches back until each step can carry them" : "You see: today's list, each launch going live once it is built"}</span>
      </div>
      {problem}

      <Verdict r={r} view={view} />
      <Sums r={r} view={view} s={s} />
      {diff && <div ref={changed} className="diff" role="status"><b>{diff.title}.</b> {diff.lines.length ? <ul>{diff.lines.map((x) => <li key={x}>{x}</li>)}</ul> : "No date, late prescription or dollar changes."}
        {replan && st.hold && <p>Another order may now do better. Press <b>Find a plan that holds</b> to look.</p>}</div>}

      <section>
        <h2>Launch dates</h2>
        {view.launches.length ? <div className="scroll"><table className="launches">
          <thead><tr><th>Launch</th><th>Promised</th><th>Starts</th><th>Answer</th><th>Why</th></tr></thead>
          <tbody>{[...view.launches].sort((a, b) => letters[a.id].localeCompare(letters[b.id])).map((l) => (
            <tr key={l.id}>
              <td><b className="flag">{letters[l.id]}</b><b>{l.name}</b><small>{num(l.volume)} prescriptions a week</small></td>
              <td>{l.promised ?? "later"}</td>
              <td><b>{l.small_running ? l.first : l.live ?? "—"}</b>{l.small_running && <small>at {l.offer_pct}%{l.live && `, all from ${l.live}`}</small>}{l.weeks_late > 0 && l.live && !l.small_running && <small>{count(l.weeks_late, "week")} late</small>}</td>
              <td><span className={`tag ${TONE[l.verdict]}`}>{l.verdict}</span></td>
              <td>{l.why}
                {l.small_start && !l.small_running && <> A small start is allowed, but it is not needed or no share of 5% or more fits.</>}
                {shown.hold && (l.small_start || l.offer_pct) && <><br /><button className="offer" disabled={locked} onClick={() => { jump.current = true; small(l); }}>
                  {l.small_start ? "Take back the small start" : `Start at ${l.offer_pct}% on ${l.offer_date}`}</button></>}</td>
            </tr>))}</tbody></table></div> : <p>There is no launch in the list. Add one under "Use your own numbers".</p>}
      </section>

      <section>
        <h2>Load on each step, % of its weekly limit</h2>
        <Grid s={s} r={r} view={view} letters={letters} />
      </section>

      <div className="two">
        <section>
          <h2>What this plan leans on</h2>
          <p>Each fix below, if it gives only half of what the plan counts on:</p>
          {view.leans_on.length ? <ul className="leans">{view.leans_on.slice(0, 4).map((x) => (
            <li key={x.id}><b>{x.name}</b>
              <span>{[...x.moves.map((m) => `${m.name}: ${m.before} → ${m.after}`),
                x.late > 0 ? `${num(x.late)} more late` : "", x.legal_weeks > 0 ? "a legal date slips" : "",
                `${usd(x.net)} over 26 weeks`].filter(Boolean).join(". ")}.</span>
              <button disabled={locked} onClick={() => { jump.current = true; tested(x.id, x.half_pct); }}>Test came back at half</button></li>))}</ul>
            : <p>No single fix at half strength makes this plan worse.</p>}
        </section>
        <section>
          <h2>Who is loaded, and what can wait</h2>
          <div className="scroll"><table><thead><tr><th>Team</th><th>Free a week</th><th>Asked for</th><th>Weeks of work</th></tr></thead>
            <tbody>{view.teams.map((t) => <tr key={t.id}><td>{t.name}</td><td>{t.free_per_week}</td><td>{t.asked}</td>
              <td className={t.weeks_of_work === null || t.weeks_of_work > 26 ? "hot" : ""}>{t.weeks_of_work === null ? (t.asked ? "nobody free" : "0") : `${t.weeks_of_work} of 26`}</td></tr>)}</tbody></table></div>
          <p className="fine">In engineer-weeks, after each team's upkeep.</p>
          {view.can_wait.length ? <p><b>Can wait:</b> {view.can_wait.map((x) => x.name).join("; ")}. Dropping all of it frees{" "}
            {num(view.can_wait.reduce((a, x) => a + x.weeks, 0))} engineer-weeks. No legal date slips, no more prescriptions are late and no money is lost in these 26 weeks.</p>
            : <p>Every fix in the list helps this plan.</p>}
        </section>
      </div>

      <section>
        <h2>The work list, in order</h2>
        <p>Each team gives its time to the top item first. Untested fixes count at {s.untested_pct}% of what is expected. Type a test result to replace that.</p>
        <div className="scroll"><table className="work"><thead><tr><th>Order</th><th>Work</th><th>Kind</th><th>Ready</th><th>Test result, %</th></tr></thead>
          <tbody>{view.order.map((id, n) => items[id] && work[id] && (
            <tr key={id}>
              <td className="moves">{n + 1}<button aria-label={`Move ${items[id].name} up`} disabled={locked || n === 0} onClick={() => move(n, -1)}>↑</button>
                <button aria-label={`Move ${items[id].name} down`} disabled={locked || n === view.order.length - 1} onClick={() => move(n, 1)}>↓</button></td>
              <td>{items[id].name}{idle.has(id) && <span className="tag">can wait</span>}
                {work[id].missed_weeks > 0 && <span className="tag bad">{count(work[id].missed_weeks, "week")} past its legal date</span>}</td>
              <td><span className={`kind ${items[id].kind}`}>{items[id].kind}</span></td>
              <td>{work[id].ready ?? "after this half"}{items[id].kind === "legal" && work[id].due && <small>due {work[id].due}</small>}</td>
              <td>{items[id].kind === "fix" ? <Num blank label={`Test result in % of expected, ${items[id].name}`} value={items[id].tested_pct} onSave={(v) => tested(id, v)} /> : ""}</td>
            </tr>))}</tbody></table></div>
      </section>

      <section>
        <h2>Note to the chief executive</h2>
        <p>Says which dates move, why, and what it costs. Dates and totals come from the plan above. If a model is connected, it words the reasons.</p>
        <button disabled={locked} onClick={() => void writeNote()}>{busy === "note" ? "Writing…" : "Write the note"}</button>
        {note && <div className="note">
          <p className="source"><b>{note.source === "model" ? `Reasons worded by a model (${note.label}). Dates and totals written by fixed rules.` : "Written by fixed rules, no model."}</b>
            {note.reason && <> {note.reason}.</>}</p>
          <pre>{note.text}</pre>
          <button onClick={() => void copy()}>Copy the note</button> <span role="status">{copied}</span></div>}
      </section>

      <details className="own">
        <summary>Use your own numbers</summary>
        <Editor s={st.scenario} save={(x) => edit(x)} refused={stale && problem} />
      </details>
      <footer>All partners, teams and numbers are invented. What you change stays in this browser and is sent to the server only to be worked out.</footer>
    </main>
  );
}
