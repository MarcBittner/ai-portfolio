import { useCallback, useEffect, useRef, useState } from "react";
import { getAnswer, getSample, getTimeline, Refused } from "./api";
import { Timeline, WeekChart } from "./charts";
import type { Answer, Call, MeasureId, Question, Row, Rule, TimelineData } from "./types";
import { long, many, pct, short } from "./view";

const KEY = "refill-desk-1";
type Tab = "calls" | "client" | "files";
type Pick = { member: string; measure: MeasureId; off: Rule[]; skip: string };
const FILES: [keyof Question & ("claims" | "members" | "stays" | "client"), string, string, boolean][] = [
  ["claims", "Pharmacy claims", "member_id, rx_number, fill_date, drug, days_supply, type (B1 billed, B2 reversed)", true],
  ["members", "Members", "member_id, enrolled_to (empty means to the end of the year)", true],
  ["stays", "Hospital stays", "member_id, admitted, discharged", false],
  ["client", "The client's own report", "member_id, measure (statin, ras or diabetes), pdc", false],
];
const STATUS: Record<Row["status"], [string, string]> = {
  secured: ["good", "Already passes"], open: ["ask", "Can still pass"], lost: ["bad", "Cannot pass"], out: ["idle", "Not in the measure"],
};

const kept = (): Partial<Question> | null => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
};
const keep = (q: Question) => {
  try { localStorage.setItem(KEY, JSON.stringify(q)); } catch { /* full or private: the page works without it */ }
};

const tabInAddress = (): Tab => (["client", "files"] as Tab[]).find((t) => location.hash === `#${t}`) ?? "calls";

export function App() {
  const [q, setQ] = useState<Question | null>(null);
  const [a, setA] = useState<Answer | null>(null);
  const [tab, setTab] = useState<Tab>(tabInAddress);
  const [pick, setPick] = useState<Pick | null>(null);
  const [error, setError] = useState<{ text: string; retry?: () => void } | null>(null);
  const turn = useRef(0);

  const ask = useCallback(async (next: Question): Promise<boolean> => {
    const mine = ++turn.current;
    try {
      const got = await getAnswer(next);
      if (mine !== turn.current) return false;
      setQ(next); setA(got); setError(null); keep(next);
      return true;
    } catch (e) {
      if (mine === turn.current) setError({ text: (e as Error).message, retry: e instanceof Refused ? undefined : () => void ask(next) });
      return false;
    }
  }, []);
  const begin = useCallback(async (fresh: boolean) => {
    try {
      const sample = await getSample();
      const old = fresh ? null : kept();
      setPick(null);
      if (!(await ask({ ...sample, ...old })) && old) await ask(sample);
    } catch (e) {
      setError({ text: (e as Error).message, retry: () => void begin(fresh) });
    }
  }, [ask]);
  useEffect(() => void begin(false), [begin]);

  const show = (p: Pick) => setPick((o) => (o && o.member === p.member && o.measure === p.measure ? null : p));
  const go = (t: Tab) => { if (t !== tabInAddress()) location.hash = t; setTab(t); setPick(null); };
  useEffect(() => {
    const back = () => { setTab(tabInAddress()); setPick(null); };
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);

  return (
    <>
      <header>
        <div>
          <h1>Refill last chance desk</h1>
          <p>For a health plan's outreach team. A member passes a measure when medicine covers at least 80% of the days (PDC, proportion of days covered). This page finds the last day a refill still helps, and puts the calls in that order.</p>
        </div>
        <button onClick={() => { go("calls"); void begin(true); }}>Reset sample data</button>
      </header>
      <nav role="tablist" aria-label="Parts of the desk">
        {([["calls", "Who to call"], ["client", "Why the client's number differs"], ["files", "Use my own files"]] as [Tab, string][]).map(([t, name]) =>
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => go(t)}>{name}</button>)}
      </nav>
      <main>
        {error && <div className="error" role="alert">{error.text} {error.retry && <button onClick={error.retry}>Try again</button>}</div>}
        {!a || !q ? !error && <p>Counting days…</p> : <>
          {tab === "calls" && <Calls q={q} a={a} ask={ask} pick={pick} show={show} open={setPick} />}
          {tab === "client" && <Client q={q} a={a} pick={pick} show={show} />}
          {tab === "files" && <Files q={q} ask={ask} done={() => go("calls")} />}
        </>}
      </main>
      <footer>Members, claims and hospital stays in the sample are invented. The count follows the public description of the measure and is not certified.</footer>
    </>
  );
}

function Calls({ q, a, ask, pick, show, open }: { q: Question; a: Answer; ask: (q: Question) => Promise<boolean>; pick: Pick | null; show: (p: Pick) => void; open: (p: Pick) => void }) {
  const t = a.totals;
  const soon = a.calls.filter((c) => c.soon), later = a.calls.filter((c) => !c.soon);
  const top = soon.find((c) => c.call_on) ?? soon[0];
  const missed = t.urgent - t.ours.reached;
  return <>
    <section className="lead">
      <h2>{t.urgent === 0 ? `No last chance ends in the next ${t.watch_days} days.`
        : `${many(t.urgent, "last chance", "last chances")} to pass ${t.urgent === 1 ? "ends" : "end"} in the next ${t.watch_days} days. ${t.this_week > 0 ? `${many(t.this_week, "member runs", "members run")} out of time this week.` : ""}`}</h2>
      <p>The score today does not show this. {many(t.under_but_lost, "result")} under 80% can no longer pass, so a call comes too late. {t.over_but_open} at 80% or more will fail without a refill in the next {t.watch_days} days. A result is one member in one measure.</p>
      {a.notes.map((n) => <p className="note" key={n}>{n}</p>)}
      {top && <button className="primary" onClick={() => { open({ member: top.member, measure: top.measures[0].measure, off: [], skip: "" }); setTimeout(() => document.getElementById(`c-${top.member}`)?.scrollIntoView({ behavior: "smooth" }), 50); }}>See the first call: {top.member}</button>}
    </section>

    <section>
      <h2>Your team</h2>
      <div className="fields">
        <Num label="Calls per working day" value={q.per_day} min={1} max={500} set={(v) => ask({ ...q, per_day: v })} />
        <Num label="Days from call to pick-up" value={q.lead} min={0} max={30} set={(v) => ask({ ...q, lead: v })} />
        <Day label="Today" value={q.today} set={(v) => void ask({ ...q, today: v })} />
      </div>
      <div className="versus">
        <Compare name="This order: nearest last day first" w={t.ours} of={t.urgent} best />
        <Compare name="The usual list: everyone under 80%, lowest first" w={t.usual} of={t.urgent} />
      </div>
      <p className="note">Last chances ending in the next {t.watch_days} days that a call reaches in time, if each call leads to a refill.
        {missed > 0 && ` ${many(missed, "is", "are")} out of reach at this pace: the pick-up would come too late. Ask the pharmacy for a faster one.`} Claims after the date in Today are left out. The sample ends on 12 Oct 2026.</p>
    </section>

    <section>
      <h2>Call list</h2>
      <p className="note">Press a member to see the year day by day, and move the refill date.</p>
      {soon.map((c) => <CallRow key={c.member} c={c} q={q} pick={pick} show={show} />)}
      {!soon.length && <p>Nobody needs a call now.</p>}
      {later.length > 0 && <details><summary>{many(later.length, "member")} can wait: the last day is more than {t.watch_days} days away</summary>
        {later.map((c) => <CallRow key={c.member} c={c} q={q} pick={pick} show={show} />)}</details>}
      <details><summary>{many(a.others.length, "result")} that need no call: already passed, cannot pass, or not in the measure</summary>
        <div className="box" tabIndex={0}><table className="cards"><thead><tr><th>Member</th><th>Measure</th><th>So far</th><th>Answer</th><th>Why</th></tr></thead>
          <tbody>{a.others.map((r) => <tr key={r.member + r.measure}><td className="nw">{r.member}</td><td>{r.name}</td><td data-label="So far">{pct(r.pdc)}</td>
            <td><span className={`tag ${STATUS[r.status][0]}`}>{STATUS[r.status][1]}</span></td><td>{r.why}</td></tr>)}</tbody></table></div></details>
    </section>

    <section>
      <h2>Which goal can still be reached</h2>
      <div className="box" tabIndex={0}><table className="cards">
        <thead><tr><th>Measure</th><th>Members</th><th>Already pass</th><th>Can still pass</th><th>Cannot</th><th>Best possible</th><th>Goal %</th><th>What that means</th></tr></thead>
        <tbody>{a.measures.map((m) => <tr key={m.id}><td className="nw">{m.name}</td><td data-label="Members">{m.members}</td><td data-label="Already pass">{m.secured}</td><td data-label="Can still pass">{m.open}</td><td data-label="Cannot">{m.lost}</td><td data-label="Best possible">{pct(m.best)}</td>
          <td data-label="Goal %"><Num bare label={`Goal for ${m.name}`} value={m.goal} min={1} max={100} set={(v) => ask({ ...q, goals: { ...q.goals, [m.id]: v } })} /></td>
          <td>{m.needed === 0 ? <span className="tag good">Reached</span> : m.reachable ? <><span className="tag ask">Open</span> {m.needed} of the {m.open} must still pass.</>
            : <><span className="tag bad">Out of reach</span> Calls help the member, not this goal.</>}</td></tr>)}</tbody>
      </table></div>
    </section>

    <section>
      <h2>When the last chances end</h2>
      <WeekChart calls={a.calls} today={a.today} perWeek={q.per_day * 5} />
    </section>
  </>;
}

function Compare({ name, w, of, best }: { name: string; w: Answer["totals"]["ours"]; of: number; best?: boolean }) {
  return <div className={best ? "side best" : "side"}><p>{name}</p>
    <strong>{w.reached} of {of} in time</strong>
    <p>{many(w.calls, "call")}, {w.wasted === 0 ? "none" : w.wasted} to a member it could not help</p></div>;
}

function Num({ label, value, min, max, set, bare }: { label: string; value: number; min: number; max: number; set: (v: number) => Promise<boolean>; bare?: boolean }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const v = Number(text), ok = text !== "" && Number.isInteger(v) && v >= min && v <= max;
  const input = <input type="number" inputMode="numeric" aria-label={label} aria-invalid={!ok} min={min} max={max} value={text}
    onChange={(e) => { setText(e.target.value); const n = Number(e.target.value); if (e.target.value !== "" && Number.isInteger(n) && n >= min && n <= max) void set(n); }}
    onBlur={() => !ok && setText(String(value))} />;
  return bare ? input : <label>{label}{input}{!ok && <small className="bad-text">{min} to {max}</small>}</label>;
}

/** Typing a year passes through 0002 and 0020, so a date counts only once it is plausible and typing has paused. */
function Day({ label, value, set }: { label: string; value: string; set: (v: string) => void }) {
  const [text, setText] = useState(value);
  const box = useRef<HTMLInputElement>(null);
  const wait = useRef<number | undefined>(undefined);
  // A late answer must not overwrite a date that is still being typed.
  useEffect(() => { if (document.activeElement !== box.current) setText(value); }, [value]);
  useEffect(() => () => clearTimeout(wait.current), []);
  const commit = (v: string, delay: number) => {
    clearTimeout(wait.current);
    if (v >= "2000-01-01" && v <= "2099-12-31" && v !== value) wait.current = window.setTimeout(() => set(v), delay);
  };
  return <label className="date">{label}<input ref={box} type="date" min="2000-01-01" max="2099-12-31" value={text}
    onChange={(e) => { setText(e.target.value); commit(e.target.value, 600); }}
    onBlur={() => { if (text >= "2000-01-01" && text <= "2099-12-31") commit(text, 0); else setText(value); }} /></label>;
}

function CallRow({ c, q, pick, show }: { c: Call; q: Question; pick: Pick | null; show: (p: Pick) => void }) {
  const m = c.measures[0];
  const open = pick?.member === c.member;
  const chosen = c.measures.find((x) => x.measure === pick?.measure) ?? m;
  return <div className="call" id={`c-${c.member}`}>
    <button className="row" aria-expanded={open} onClick={() => show({ member: c.member, measure: open ? pick!.measure : m.measure, off: [], skip: "" })}>
      <b>{c.member}</b>
      <span>{!c.soon ? <span className="tag idle">No call yet</span> : c.call_on ? <span className="tag ask">Call {long(c.call_on)}</span> : <span className="tag bad">{c.call_by < q.today ? "Needs faster pick-up" : "No free call in time"}</span>}</span>
      <span className="what">{c.measures.map((x) => x.name).join(", ")}<small>{m.runs_out! <= q.today ? "Out of medicine now" : `Medicine runs out on ${short(m.runs_out!)}`}. {m.why}</small></span>
      <span className="by">last day <b>{long(c.last_refill)}</b></span>
    </button>
    {open && <div className="detail">
      {c.measures.length > 1 && <div className="chips">{c.measures.map((x) =>
        <button key={x.measure} aria-pressed={x.measure === chosen.measure} onClick={() => x.measure !== chosen.measure && show({ member: c.member, measure: x.measure, off: [], skip: "" })}>{x.name}, last day {short(x.last_refill!)}</button>)}</div>}
      <p>{pct(chosen.pdc)} of days covered so far. {chosen.missed} days missed, {chosen.allowed} allowed for the whole period.{" "}
        {chosen.one_fill_90 ? <>One 90-day fill picked up by <b>{long(chosen.one_fill_90)}</b> is enough to pass.</> : "One 90-day fill is not enough. It takes a refill by the last day and no gap after it."}</p>
      <Loaded q={q} pick={{ member: c.member, measure: chosen.measure, off: [], skip: "" }} />
    </div>}
  </div>;
}

function Loaded({ q, pick }: { q: Question; pick: Pick }) {
  const [d, setD] = useState<TimelineData | string | null>(null);
  const [again, setAgain] = useState(0);
  const { member, measure, skip } = pick, off = pick.off.join();
  useEffect(() => {
    let live = true;
    setD(null);
    getTimeline(q, member, measure, off ? off.split(",") as Rule[] : [], skip).then((x) => live && setD(x), (e) => live && setD((e as Error).message));
    return () => { live = false; };
  }, [q, member, measure, off, skip, again]);
  if (d === null) return <div className="holder">Drawing the year…</div>;
  if (typeof d === "string") return <p className="error">{d} <button onClick={() => setAgain(again + 1)}>Try again</button></p>;
  return <Timeline key={d.member + d.measure + d.today} data={d} />;
}

function Client({ q, a, pick, show }: { q: Question; a: Answer; pick: Pick | null; show: (p: Pick) => void }) {
  const c = a.client;
  if (!c) return <section className="lead"><h2>No client report is loaded.</h2><p>Add one under <b>Use my own files</b>.</p></section>;
  const flips = c.rows.filter((r) => r.flips).length;
  return <>
    <section className="lead">
      <h2>{c.rows.length} of {c.compared} numbers in the client's report are more than half a point away from ours.</h2>
      <p>{flips === 0 ? "None of them changes who is over 80% today." : `${many(flips, "one changes", "of them change")} who is over 80% today.`} For each one, the desk recounts with rules switched off, or with one fill left out, to find what gives the client's number. Both counts run up to {long(a.today)}, so the client's report must end on that day too.</p>
      <ul className="causes">{c.groups.map(([name, n]) => <li key={name}><b>{n}</b> {name}</li>)}</ul>
      {c.absent.length > 0 && <p className="note">In their report but without a fill here: {c.absent.slice(0, 10).join(", ")}{c.absent.length > 10 ? ` and ${c.absent.length - 10} more` : ""}.</p>}
    </section>
    <section>
      <h2>Each difference</h2>
      <p className="note">Press a row to see the year. When a cause was found, both counts are drawn.</p>
      {c.rows.map((r) => {
        const open = pick?.member === r.member && pick.measure === r.measure;
        return <div className="call" key={r.member + r.measure}>
          <button className="row" aria-expanded={open} onClick={() => show({ member: r.member, measure: r.measure, off: r.off, skip: r.skip })}>
            <b>{r.member}</b><span>theirs {pct(r.theirs)}<br />ours {pct(r.ours)}</span>
            <span className="what">{r.text}<small>{r.name}</small></span>
            <span>{r.flips && <span className="tag bad">Crosses 80%</span>}{r.cause === "unknown" && <span className="tag ask">Ask the client</span>}</span>
          </button>
          {open && <div className="detail"><Loaded q={q} pick={{ member: r.member, measure: r.measure, off: r.off, skip: r.skip }} /></div>}
        </div>;
      })}
      {!c.rows.length && <p>All numbers agree within half a point.</p>}
    </section>
  </>;
}

function Files({ q, ask, done }: { q: Question; ask: (q: Question) => Promise<boolean>; done: () => void }) {
  const [draft, setDraft] = useState(q);
  const [busy, setBusy] = useState(false);
  return <section>
    <h2>Use my own files</h2>
    <p>CSV files with a header line. Use test data or pseudonyms, not real names. The server counts and forgets; your browser remembers the text until you press <b>Reset sample data</b>.</p>
    {FILES.map(([k, name, cols, must]) => <div className="file" key={k}>
      <label htmlFor={`f-${k}`}>{name}{must ? "" : " (optional)"}</label><p className="note">Columns: {cols}</p>
      <textarea id={`f-${k}`} rows={6} spellCheck={false} value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
      <input type="file" accept=".csv,text/csv,text/plain" aria-label={`Load a file for ${name}`} onChange={async (e) => { const f = e.target.files?.[0]; if (f) { const text = await f.text(); setDraft((d) => ({ ...d, [k]: text })); } }} />
    </div>)}
    <Day label="Claims are complete up to" value={draft.today} set={(v) => setDraft((d) => ({ ...d, today: v }))} />
    <p className="buttons"><button className="primary" disabled={busy} onClick={async () => { setBusy(true); const ok = await ask({ ...draft, per_day: q.per_day, lead: q.lead, goals: q.goals }); setBusy(false); if (ok) done(); else scrollTo(0, 0); }}>Count these files</button>{" "}
      <button onClick={() => setDraft({ ...draft, claims: "", members: "", stays: "", client: "" })}>Empty all boxes</button></p>
  </section>;
}
