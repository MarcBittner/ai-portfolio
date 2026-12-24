"use client";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { OwnData } from "./OwnData";
import { Row } from "./Row";
import type { Answer, Kind, Note, Plan, Result, Team } from "./types";
import { TEAMS } from "./types";
import { count, day, dollars, moved, monday, pct, people, says, thursday } from "./view";

const SAVED = "release-plan-1";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your input is still here, so try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error ?? "The server did not answer. Try again in a moment.");
  return data as T;
}

function store(plan: Plan | null) {
  try {
    if (plan) localStorage.setItem(SAVED, JSON.stringify(plan));
    else localStorage.removeItem(SAVED);
  } catch { /* private windows may refuse storage; the page works without it */ }
}

export default function Page() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [changes, setChanges] = useState<ReturnType<typeof moved> | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<Note | null>(null);
  const [writing, setWriting] = useState(false);
  const turn = useRef(0);
  const last = useRef<Result | null>(null);

  const take = useCallback(async (ask: () => Promise<Answer>, fresh = false): Promise<string> => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const a = await ask();
      if (mine !== turn.current) return "";
      setChanges(fresh || !last.current ? null : moved(last.current, a.result));
      last.current = a.result;
      setPlan(a.plan);
      setResult(a.result);
      setNote(null);
      setError("");
      store(fresh ? null : a.plan);
      return "";
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return (e as Error).message;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const sample = useCallback(() => {
    setOpen(null);
    return take(() => call<Answer>("/api/sample"), true);
  }, [take]);
  const change = useCallback((next: Plan) => take(() => call<Answer>("/api/plan", next)), [take]);

  useEffect(() => {
    let saved: Plan | null = null;
    try {
      saved = JSON.parse(localStorage.getItem(SAVED) ?? "null");
    } catch { /* unreadable storage counts as empty */ }
    if (saved) void change(saved).then((bad) => { if (bad && !last.current) void sample(); });
    else void sample();
  }, [change, sample]);

  if (!plan || !result) {
    return (
      <main>
        <Head />
        {error ? <p className="alert" role="alert">{error} <button onClick={() => void sample()}>Try again</button></p>
          : <p>Working out the plan…</p>}
      </main>
    );
  }

  const isThursday = plan.changes.some((c) => c.patched_pct !== null);
  const byHand = plan.changes.some((c) => c.locked) && !isThursday;
  const lock = (id: string, kind: Kind | null) =>
    change({ ...plan, changes: plan.changes.map((c) => (c.id === id ? { ...c, locked: kind } : c)) });

  return (
    <main aria-busy={busy}>
      <Head />
      {error && <p className="alert" role="alert">{error}</p>}

      <section className="verdict" aria-label="The week in two lines">
        <div className="bad">
          <h2>Ship {plan.changes.length === 1 ? "it" : `all ${plan.changes.length}`} as asked</h2>
          <p className="big">{pct(result.as_asked.broken_pct_peak)}</p>
          <p>of app users lose a screen. That is {people(result.as_asked.broken_people_peak)} people.</p>
        </div>
        <div className="good">
          <h2>{isThursday ? "The plan on Thursday" : byHand ? "The plan with your choices" : "The advised plan"}</h2>
          <p className="big">{pct(result.broken_pct_peak)}</p>
          <p>at most, and your limit is {plan.limit_pct}%. Worth {dollars(result.score)} over {count(plan.weeks, "week")},
            after lost use and engineering days.
            {byHand && result.ideal > result.score + 0.5 && <> The advice alone is worth {dollars(result.ideal)}.</>}</p>
        </div>
      </section>
      {result.violations.map((v) => <p className="alert" key={v}>Your choice goes over: {v}</p>)}
      {result.wall && <p className="notice">This plan makes everyone below version {result.wall} update. See “Force an update” below.</p>}
      {!result.exact && <p className="notice">With this many equal choices the search stopped early. The plan is within every limit, but a slightly better one may exist.</p>}

      <Inputs plan={plan} result={result} locked={isThursday} onChange={change} />

      <div className="moved" role="status">
        {changes && (changes.length === 0 ? <p>No decision moved.</p> : (
          <>
            <p><strong>{changes.length === 1 ? "1 decision moved:" : `${changes.length} decisions moved:`}</strong></p>
            <ul>{changes.map((m) => <li key={m.title}><b>{m.title}</b>: {m.from} → {m.to}. {m.why && <span>Why not “{m.from}”: {m.why}</span>}</li>)}</ul>
          </>
        ))}
      </div>

      <section>
        <div className="bar">
          <h2>{isThursday ? "Thursday: what goes on" : `Week of ${day(plan.week_of)}: what goes out`}</h2>
          {isThursday && <button onClick={() => void change(monday(plan))}>Back to Monday</button>}
          {byHand && <button onClick={() => void change(monday(plan))}>Use the advice for all</button>}
          <button onClick={() => void sample()}>Reset sample data</button>
        </div>
        <p className="hint">Each column is an app version still on phones, with its share of app users. ✕ means the changed response breaks a screen there. Press a change to see its ways out.</p>
        <div className="scroll">
          <table className="matrix">
            <thead>
              <tr>
                <th scope="col">Change</th>
                {result.builds.map((b) => (
                  <th scope="col" className="ver" key={b.name}>{b.name}<small>{pct((100 * b.now) / result.users_now)}</small></th>
                ))}
                <th scope="col">Decision</th>
              </tr>
            </thead>
            <tbody>
              {result.decisions.map((d, i) => (
                <Fragment key={d.id}>
                  <tr className={open === d.id ? "open" : ""}>
                    <th scope="row">
                      <button className="link" aria-expanded={open === d.id} onClick={() => setOpen(open === d.id ? null : d.id)}>{d.title}</button>
                      <small>{dollars(plan.changes[i]?.value_per_week ?? 0)} a week, by your estimate</small>
                    </th>
                    {result.builds.map((b) => {
                      const c = b.cells[i];
                      return <td className={`cell ${c?.problems.length ? "no" : ""}`} key={b.name}>{c?.problems.length ? "✕" : c?.unproven.length ? "?" : "·"}</td>;
                    })}
                    <td className="decision">
                      <span className="breaks">{d.breaks.length ? `Breaks ${d.breaks.join(", ")}: ${pct((100 * d.people_now) / result.users_now)} of users` : "Breaks no app version"}</span>
                      <strong className={`tag ${d.kind}`}>{says(d)}</strong>
                      {d.locked && <small>{isThursday ? "As decided on Monday" : `Your choice${d.against_advice > 0.5 ? `, ${dollars(d.against_advice)} less than the advice` : ""}`}</small>}
                      {!d.locked && d.kind === "patch" && d.needs_reach !== null && <small>Server changes once {d.needs_reach}% have the patch</small>}
                    </td>
                  </tr>
                  {open === d.id && plan.changes[i] && (
                    <tr className="detail"><td colSpan={result.builds.length + 2}>
                      <Row key={d.id} d={d} change={plan.changes[i]} plan={plan} result={result} index={i} isThursday={isThursday}
                        onLock={(k) => void lock(d.id, k)} onReach={(n) => void change(thursday(plan, result, d.id, n))} />
                    </td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
        {plan.changes.length === 0 && <p>No change wants to go out. Add one under “Use your own data”.</p>}
      </section>

      {!isThursday && <div className="two"><MoreDays result={result} /><Walls plan={plan} result={result} /></div>}

      <Leaving result={result} />

      <section>
        <h2>Tell the others</h2>
        <p className="hint">A note for colleagues outside engineering. Code writes the decisions and the totals. A model, if one is connected, only words the reasons.</p>
        <button disabled={writing} onClick={async () => {
          const mine = turn.current;
          setWriting(true);
          try {
            const n = await call<Note>("/api/note", plan);
            if (mine === turn.current) setNote(n);
          } catch (e) { setError((e as Error).message); } finally { setWriting(false); }
        }}>{writing ? "Writing…" : "Write the note"}</button>
        {note && (
          <div className="note">
            <p className="source">{note.source === "model" ? "Reasons worded by a language model and checked by code." : `Written by rules, without a model. ${note.why}`}</p>
            {note.refused.length > 0 && <p className="source">Not used from the model: {note.refused.join("; ")}.</p>}
            <pre>{note.text}</pre>
          </div>
        )}
      </section>

      <OwnData plan={plan} onPlan={change} onUsage={(text) => take(() => call<Answer>("/api/usage", { plan, text }))} />

      <footer>All data on this page is invented. Your input stays in this browser. The server works out each answer and keeps nothing.</footer>
    </main>
  );
}

function Head() {
  return (
    <header>
      <h1>What can go out this week without breaking old versions of the app?</h1>
      <p>For whoever leads engineering on a website, phone apps and one API. The website changes in minutes. Phones keep an old app version for weeks, and a changed API or assistant response can break a screen there. This page picks a way out for each change inside your teams’ free days.</p>
    </header>
  );
}

function Num({ label, value, max, step = 1, unit, disabled, onChange }: {
  label: string; value: number; max: number; step?: number; unit?: string; disabled?: boolean; onChange: (n: number) => void;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && n >= 0 && n <= max;
  const commit = (v: number) => { setText(String(v)); if (v !== value) onChange(v); };
  return (
    <div className="num">
      <span>{label}{unit && <small> {unit}</small>}</span>
      <div>
        <button aria-label={`Less: ${label}`} disabled={disabled || value <= 0} onClick={() => commit(Math.max(0, value - step))}>−</button>
        <input aria-label={label} inputMode="decimal" value={text} disabled={disabled} aria-invalid={!ok}
          onChange={(e) => setText(e.target.value)} onBlur={() => (ok ? commit(n) : setText(String(value)))}
          onKeyDown={(e) => { if (e.key === "Enter" && ok) commit(n); }} />
        <button aria-label={`More: ${label}`} disabled={disabled || value >= max} onClick={() => commit(Math.min(max, value + step))}>+</button>
      </div>
      {!ok && <em>0 to {max}</em>}
    </div>
  );
}

const TEAM: Record<Team, string> = { backend: "Backend days free", mobile: "Mobile days free", web: "Web days free" };

function Inputs({ plan, result, locked, onChange }: { plan: Plan; result: Result; locked: boolean; onChange: (p: Plan) => void }) {
  return (
    <section className="inputs" aria-label="What you have this week">
      {TEAMS.map((t) => (
        <Num key={t} label={TEAM[t]} unit={`${result.days[t].used} used`} value={plan.free_days[t] ?? 0} max={100} disabled={locked}
          onChange={(n) => onChange({ ...plan, free_days: { ...plan.free_days, [t]: n } })} />
      ))}
      <Num label="App users who may lose a screen" unit="%" value={plan.limit_pct} max={100} disabled={locked} onChange={(n) => onChange({ ...plan, limit_pct: n })} />
      <Num label="Phones a patch reaches by Thursday" unit="%" value={plan.patch_reach_pct} max={100} disabled={locked} onChange={(n) => onChange({ ...plan, patch_reach_pct: n })} />
    </section>
  );
}

function MoreDays({ result }: { result: Result }) {
  return (
    <section>
      <h2>Where one more day would help</h2>
      <ul className="plain">
        {result.more_days.map((m) => (
          <li key={m.team}>
            {m.days === null ? <><b>{m.team[0]!.toUpperCase() + m.team.slice(1)}</b>: up to 3 more days change nothing this week.</>
              : <><b>{count(m.days, `more ${m.team} day`)}</b>: {dollars(m.gain)} more over the plan. {m.moves.map((x) => `${x.title}: ${says({ kind: x.from, until: null, patched_pct: null }).toLowerCase()} → ${says({ kind: x.to, until: null, patched_pct: null }).toLowerCase()}`).join(". ")}{m.moves.length > 0 && "."}</>}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Walls({ plan, result }: { plan: Plan; result: Result }) {
  return (
    <section>
      <h2>Force an update instead?</h2>
      {result.walls.length === 0 ? <p>No old version breaks, so there is nothing to force.</p> : (
        <ul className="plain">
          {result.walls.map((w) => (
            <li key={w.version}><b>Below {w.version}</b>: {people(w.blocked)} people meet the wall, {people(w.lost)} are lost
              ({pct(w.lost_pct)}): phones too old to update, and {plan.quit_pct}% of the rest who leave.{" "}
              {!w.feasible ? "Over your limit." : result.wall === w.version ? "This is part of the plan."
                : `The best plan with it is worth ${dollars(w.score ?? 0)}, ${dollars(result.score - (w.score ?? 0))} less.`}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Leaving({ result }: { result: Result }) {
  const at = [0, 1, 2, 3, 4, 6, 8, 11].filter((w) => w < result.week_dates.length);
  return (
    <section>
      <h2>How fast old versions leave</h2>
      <p className="hint">Worked out from the weekly counts you give. The newest version takes over those who update.</p>
      <div className="scroll">
        <table className="leaving">
          <thead><tr><th scope="col">Version</th><th scope="col">Stay each week</th><th scope="col">Cannot update</th><th scope="col">Can be patched</th>{at.map((w) => <th scope="col" key={w}>{day(result.week_dates[w]!)}</th>)}</tr></thead>
          <tbody>
            {result.builds.map((b) => (
              <tr key={b.name}><th scope="row">{b.name}</th><td>{Math.round(b.keep * 100)}%</td><td>{people(b.stuck)}</td><td>{b.patchable ? "yes" : "no"}</td>{at.map((w) => <td key={w}>{people(b.by_week[w]!)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
