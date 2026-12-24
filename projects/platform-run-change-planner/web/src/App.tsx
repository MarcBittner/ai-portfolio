import { useEffect, useMemo, useRef, useState } from "react";
import { bookTotals, ledger } from "./books";
import { RULES } from "./defaults";
import { evaluate, forecast, instead, type Rule, type Settings } from "./engine";
import { Plan } from "./Plan";
import { SAMPLE } from "./sample";
import { fresh, load, save, TABS, type State, type Tab } from "./store";
import { readAll, toCsv, withValue, type Texts } from "./tables";
import {
  advice, count, coverText, dates, differences, freezeWeeks, holding, holds, kept, list, money, movedHours, movedTypes, note, num, open, reason, trade, wayOut, week, type Dates,
} from "./words";

const store = (() => { try { return window.localStorage; } catch { return undefined; } })();
const tabFromHash = (): Tab => { const h = window.location.hash.slice(1); return Object.hasOwn(TABS, h) ? (h as Tab) : "promises"; };

function download(name: string, rows: (string | number)[][]) {
  const url = URL.createObjectURL(new Blob([toCsv(rows)], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Text the reader types; only a value inside the limits reaches the plan. */
function Amount({ label, value, max, onChange, prefix }: { label: string; value: number; max: number; onChange: (n: number) => void; prefix?: string }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t.replace(/,/g, "")) === value ? t : String(value))), [value]);
  const read = (t: string) => { const c = t.replace(/[,\s$]/g, ""); return /^\d+$/.test(c) && Number(c) <= max ? Number(c) : null; };
  const bad = read(text) === null;
  return (
    <span className="amount">
      {prefix}
      <input aria-label={label} inputMode="numeric" value={text} aria-invalid={bad} maxLength={12}
        onChange={(e) => { setText(e.target.value); const n = read(e.target.value); if (n !== null && n !== value) onChange(n); }} />
      {bad && <em role="alert">Whole number up to {max.toLocaleString("en-US")}. Still using {value.toLocaleString("en-US")}.</em>}
    </span>
  );
}

function Freeze({ value, onChange }: { value: number[]; onChange: (w: number[]) => void }) {
  const [text, setText] = useState(value.join(", "));
  const joined = value.join(", ");
  useEffect(() => setText((t) => (freezeWeeks(t)?.join(", ") === joined ? t : joined)), [joined]);
  const bad = freezeWeeks(text) === null;
  return (
    <span className="amount">
      <input aria-label="No go-live in weeks" value={text} aria-invalid={bad} maxLength={40}
        onChange={(e) => { setText(e.target.value); const w = freezeWeeks(e.target.value); if (w && w.join(", ") !== joined) onChange(w); }} />
      {bad && <em role="alert">Week numbers from 1 to 13, such as 12, 13.</em>}
    </span>
  );
}

function Split({ label, run, total }: { label: string; run: number; total: number }) {
  const p = total ? Math.round((100 * run) / total) : 0;
  return (
    <div className="split">
      <span>{label}</span>
      <div className="bar" role="img" aria-label={`${label}: run ${p} percent, change ${100 - p} percent`} title={`Run ${num(run)} hours, change ${num(total - run)} hours`}>
        {p > 0 && <i className="run" style={{ width: `${p}%` }} />}
        {p < 100 && <i className="change" style={{ width: `${100 - p}%` }} />}
      </div>
      <b>{p}% run</b>
    </div>
  );
}

const Mark = ({ ok, children }: { ok: boolean; children: React.ReactNode }) => <span className={ok ? "mark good" : "mark bad"}>{ok ? "✓" : "✕"} {children}</span>;

export function App() {
  const [s, setS] = useState<State>(() => load(store));
  const [tab, setTab] = useState<Tab>(tabFromHash);
  const [saved, setSaved] = useState(true);
  const [notice, setNotice] = useState("");
  const top = useRef<HTMLElement>(null);

  useEffect(() => setSaved(save(store, s)), [s]);
  useEffect(() => {
    const back = () => setTab(tabFromHash());
    window.addEventListener("hashchange", back);
    return () => window.removeEventListener("hashchange", back);
  }, []);
  const go = (t: Tab) => {
    if (t !== tabFromHash()) window.location.hash = t;
    setTab(t);
    setNotice("");
    window.scrollTo(0, 0);
    top.current?.focus({ preventScroll: true });
  };

  const data = useMemo(() => readAll(s.texts).data!, [s.texts]);
  const set = s.set;
  const e = useMemo(() => evaluate(data, set), [data, set]);
  const books = useMemo(() => ledger(data, e.sorted), [data, e]);
  const paper = useMemo(() => forecast(data, set, e.charged), [data, set, e]);
  const sortedPlan = useMemo(() => forecast(data, set, e.actual), [data, set, e]);
  const items = open(data.items);
  const m = movedHours(e.sorted);
  const pct = (n: number) => (m.total ? Math.round((100 * n) / m.total) : 0);
  const published = e.options[0];
  const chosen = e.options.find((o) => o.id === s.option) ?? e.recommended ?? e.cheapest ?? e.options[1];
  const adv = advice(e, set);
  const weeks = Object.values(e.actual)[0].length;

  const free = useMemo(() => {
    if (!Object.keys(set.choice).length) return null;
    const own = evaluate(data, { ...set, choice: {} });
    return own.options.find((o) => o.id === chosen.id) ?? null;
  }, [data, set, chosen.id]);

  /** Where the plan stood when the reader began to type, so that a change is compared with that and not with the last key. */
  const before = useRef<{ dates: Dates; option: string } | null>(null);
  const now = () => ({ dates: dates(chosen.plan), option: wayOut(chosen) });
  const change = (cause: string, more: Partial<Settings>, option: string | null = s.option) =>
    setS((p) => ({ ...p, set: { ...p.set, ...more }, option, change: { cause, ...(before.current ?? now()) } }));
  const choose = (code: string, v: string) => {
    const choice = { ...set.choice };
    if (v === "keep" || v === "stop") choice[code] = v; else delete choice[code];
    change(v === "keep" ? `You keep ${code}.` : v === "stop" ? `You stop ${code}.` : `The tool decides on ${code} again.`, { choice });
  };
  const setValue = (code: string, value: number) => {
    const texts = { ...s.texts, work: withValue(s.texts.work, code, value) };
    setS((p) => ({ ...p, texts, own: true, change: { cause: `${code} is now worth ${money(value)} a week.`, ...(before.current ?? now()) } }));
  };
  const reset = () => {
    if ((s.signed || (s.own && s.texts.log !== SAMPLE.log)) && !window.confirm(`This removes ${s.own ? "your tables and changes" : "your changes"}${s.signed ? " and the signed note" : ""}. Go back to the sample?`)) return;
    setS(fresh()); go("promises"); setNotice("The sample data is back.");
  };

  const what = s.change && (
    <p className="changed" role="status">
      <b>{s.change.cause}</b>{" "}
      {s.change.option !== wayOut(chosen) && `The way out is now "${wayOut(chosen)}". `}
      {differences(s.change.dates, dates(chosen.plan)).join(" ") || "No date in the plan moves."}
    </p>
  );
  const since = s.signed ? differences(s.signed.dates, dates(chosen.plan)) : [];

  return (
    <>
      <header>
        <div>
          <h1>Platform run and change planner</h1>
          <p>You answer for an enterprise platform and gave the executive team dates for this quarter. Do they still hold once keeping the platform running is paid for?</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {(Object.keys(TABS) as Tab[]).map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>{TABS[t]}</button>)}
      </nav>
      <main ref={top} tabIndex={-1} onFocusCapture={(x) => { before.current = x.target instanceof HTMLInputElement ? now() : null; }} onBlurCapture={() => { before.current = null; }}>
        <p className="tiny">{!s.own ? "Sample: an invented home care provider" : s.texts.log === SAMPLE.log ? "The invented sample with your changes" : "Your own tables"}, {count(data.people.length, "person", "people")}, a quarter of 13 weeks. {saved ? "Your changes stay in this browser." : "This browser does not keep your changes."}</p>
        {notice && <p className="changed" role="status">{notice}</p>}
        {since.length > 0 && <p className="warn" role="status"><b>Since you signed, the plan has changed.</b> {since.join(" ")}</p>}

        {tab === "promises" && <>
          {!s.sorted ? <>
            <h2>On paper, {holding(items, paper).length} of {items.length} dates hold.{m.toRun > 0 && " The tickets tell another story."}</h2>
            <p>{m.toRun ? `But ${num(m.toRun)} of the ${num(m.chargedChange)} hours charged to enhancements last quarter were run work by their tickets: ${movedTypes(e.sorted)}. The plan counts those hours as free.` : "No run work was charged to enhancements last quarter."}</p>
          </> : !s.replayed ? <>
            <h2>With the hours sorted, {holding(items, sortedPlan).length} of {items.length} dates hold.</h2>
            <p>Keeping the platform running took {pct(m.runTrue)}% of the team, {pct(m.runCharged) === pct(m.runTrue) ? "as the books say" : `not the ${pct(m.runCharged)}% in the books`}. {holding(items, sortedPlan).length < items.length ? "What is left after an average week is too little for all the announced dates." : "What is left after an average week is enough for all the announced dates."}</p>
          </> : <>
            <h2>If this quarter runs like the last one, {holding(items, published.replay).length} of {items.length} dates hold.</h2>
            <p>{published.faults.find((f) => f.includes("must land")) ?? "The items that must land are on time."} The replay takes last quarter's run work week by week, first, and gives the rest to the announced plan.</p>
          </>}
          <div className="splits">
            <Split label="As charged" run={m.runCharged} total={m.total} />
            {s.sorted && <Split label="As the tickets say" run={m.runTrue} total={m.total} />}
            <p className="legend"><i className="run" /> Run: keeping the platform going <i className="change" /> Change: enhancements</p>
          </div>
          <p className="next">
            {!s.sorted ? <button className="main" onClick={() => setS((p) => ({ ...p, sorted: true }))}>Sort the hours by ticket</button>
              : !s.replayed ? <button className="main" onClick={() => setS((p) => ({ ...p, replayed: true }))}>Replay last quarter</button>
                : <button className="main" onClick={() => go("ways")}>Find a way out</button>}
            {s.sorted && <button onClick={() => go("books")}>See which hours moved</button>}
          </p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Item</th><th>Announced</th><th>On paper</th>{s.sorted && <th>Hours sorted</th>}{s.replayed && <th>In the replay</th>}</tr></thead>
              <tbody>{items.map((i) => (
                <tr key={i.code}>
                  <th scope="row">{i.code} {i.name}{e.musts.has(i.code) && <span className="must">must land</span>}</th>
                  <td data-label="Announced">Week {i.due}</td>
                  <td data-label="On paper"><Mark ok={holds(i, paper[i.code])}>{week(paper[i.code].land)}</Mark></td>
                  {s.sorted && <td data-label="Hours sorted"><Mark ok={holds(i, sortedPlan[i.code])}>{week(sortedPlan[i.code].land)}</Mark></td>}
                  {s.replayed && <td data-label="In the replay"><Mark ok={holds(i, published.replay[i.code])}>{week(published.replay[i.code].land)}</Mark></td>}
                </tr>))}
              </tbody>
            </table>
          </div>
          <p className="tiny">Must-land items take their hours first, then the others by announced date. "On paper" and "Hours sorted" set aside an average week of run work.</p>
        </>}

        {tab === "books" && <Books s={s} e={e} rows={books} set={set} change={change} next={() => go("ways")} />}

        {tab === "ways" && <>
          <h2>{adv.title}</h2>
          <p>{adv.text}</p>
          {adv.raise.length > 0 && <p className="next">{adv.raise.map((n) => <button key={n} className={adv.ok ? "" : "main"} onClick={() => change(`The limit is now ${money(n)}.`, { cap: n }, null)}>Raise the limit to {money(n)}</button>)}</p>}
          <div className="controls">
            <label>Set aside run hours for
              <select aria-label="Set aside run hours for" value={String(set.cover)} onChange={(x) => { const cover = x.target.value === "avg" ? "avg" as const : Number(x.target.value); change(`Run hours now cover ${coverText(cover, weeks)}.`, { cover }); }}>
                <option value="avg">an average week</option>
                {[...new Set([4, 3, 2, 1, 0, ...(set.cover === "avg" ? [] : [set.cover])])].filter((k) => k < weeks || k === set.cover).sort((a, b) => b - a).map((k) => <option key={k} value={k}>{k ? `${Math.max(1, weeks - k)} of ${weeks} weeks` : `all ${weeks} weeks`}</option>)}
              </select>
            </label>
            <label>Extra money you can approve<Amount label="Extra money you can approve" prefix="$" value={set.cap} max={5000000} onChange={(cap) => change(`The limit is now ${money(cap)}.`, { cap })} /></label>
            <label>Hourly rate of a new contractor<Amount label="Hourly rate of a new contractor" prefix="$" value={set.rate} max={1000} onChange={(rate) => change(`A new contractor now costs ${money(rate)} an hour.`, { rate })} /></label>
            <label>No go-live in weeks<Freeze value={set.freeze} onChange={(freeze) => change(freeze.length ? `No go-live in ${freeze.length > 1 ? "weeks" : "week"} ${list(freeze.map(String))}.` : "Go-lives are allowed in every week.", { freeze })} /></label>
          </div>
          {what}
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Way out</th><th className="money">Extra money</th><th>What must land, and run work</th><th>New dates that hold in the replay</th><th>Value in 12 months, less extra money</th><th></th></tr></thead>
              <tbody>{e.options.map((o) => {
                const k = kept(o);
                return (
                  <tr key={o.id} className={o === chosen ? "chosen" : ""}>
                    <th scope="row">{wayOut(o)}{o === e.recommended && <span className="tag">advised</span>}</th>
                    <td data-label="Extra money">{money(o.spend.total)}{o.spend.total > 0 && <small>{money(o.spend.run)} run, {money(o.spend.change)} change</small>}{o.idle > 0.5 && <small>{num(o.idle)} paid hours without work yet</small>}{o.overCap && <small className="badtext">✕ over your limit</small>}</td>
                    <td data-label="Must land, run work">{o.faults.length ? <span className="badtext">✕ {o.faults.join(" ")}</span> : <Mark ok>On time and covered</Mark>}</td>
                    <td data-label="Dates that hold">{k.hold} of {k.dates}{k.broken.length > 0 && <small className="badtext">late in the replay: {list(k.broken)}</small>}</td>
                    <td data-label="Value less money">{money(o.net)}</td>
                    <td>{o.kind === "published" ? <small>to compare</small> : o === chosen ? <small>shown below</small> : <button onClick={() => setS((p) => ({ ...p, option: o.id, change: { cause: "You look at another way out.", dates: dates(chosen.plan), option: wayOut(chosen) } }))}>Show this one</button>}</td>
                  </tr>);
              })}</tbody>
            </table>
          </div>
          <p className="tiny">A new contractor was tried in each skill for 8, 16, 24 and 32 hours a week. The list shows what works in the best skill. Value counts each item's weekly value from its go-live in the replay to week 52. These values are estimates, so a dearer way out is advised only when it brings more than 5% on top.</p>
          <h3>{wayOut(chosen)}: the new dates</h3>
          {free && Math.round(free.net - chosen.net) !== 0 && <p className="warn">Your keep and stop choices {free.net > chosen.net ? "cost" : "bring"} {money(Math.abs(free.net - chosen.net))} over 12 months compared with the tool's own order.</p>}
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Item</th><th>Announced</th><th>New date</th><th>In the replay</th><th>Why</th><th>Value a week</th><th>Your call</th></tr></thead>
              <tbody>{items.map((i) => {
                const p = chosen.plan[i.code];
                const r = chosen.replay[i.code];
                const must = e.musts.has(i.code);
                return (
                  <tr key={i.code}>
                    <th scope="row">{i.code} {i.name}{must && <span className="must">must land</span>}</th>
                    <td data-label="Announced">Week {i.due}</td>
                    <td data-label="New date"><b>{week(p.land)}</b></td>
                    <td data-label="In the replay">{p.land === null && !must ? "Not started" : <Mark ok={r.land !== null && r.land <= (p.land ?? i.due)}>{week(r.land)}</Mark>}</td>
                    <td data-label="Why"><span>{reason(i, p, must)} {trade(i.code, chosen, instead(data, set, chosen, i.code))}</span></td>
                    <td data-label="Value a week">{must ? "Must land" : <Amount label={`Value a week of ${i.code}`} prefix="$" value={i.value} max={1000000} onChange={(v) => setValue(i.code, v)} />}</td>
                    <td data-label="Your call">{must ? "Fixed" : <select aria-label={`Your call on ${i.code}`} value={set.choice[i.code] ?? ""} onChange={(x) => choose(i.code, x.target.value)}><option value="">Tool decides</option><option value="keep">Keep</option><option value="stop">Stop</option></select>}</td>
                  </tr>);
              })}</tbody>
            </table>
          </div>
          <p className="next"><button className="main" onClick={() => go("plan")}>See the weeks</button><button onClick={() => go("note")}>Go to the decision note</button></p>
        </>}

        {tab === "plan" && <Plan option={chosen} items={items} musts={e.musts} actual={e.actual} reserve={e.reserve} next={() => go("note")} />}

        {tab === "note" && <Note text={note(data, set, e, chosen)} s={s} sign={(text) => setS((p) => ({ ...p, signed: { at: new Date().toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" }), text, dates: dates(chosen.plan) } }))}
          ok={!chosen.faults.length && !chosen.overCap} csv={() => download("new-dates.csv", [["Code", "Item", "Must land", "Announced week", "New week", "Replay week", "Reason"], ...items.map((i) => [i.code, i.name, e.musts.has(i.code) ? "yes" : "no", i.due, chosen.plan[i.code].land ?? "", chosen.replay[i.code].land ?? "", reason(i, chosen.plan[i.code], e.musts.has(i.code))])])} />}

        {tab === "data" && <Own s={s} use={(texts) => { setS({ ...fresh(), set: { ...fresh().set, rules: s.set.rules, runBudget: set.runBudget, changeBudget: set.changeBudget }, texts, own: true }); go("promises"); setNotice("Your tables are in use."); }} />}
      </main>
    </>
  );
}

function Books({ s, e, rows, set, change, next }: {
  s: State; e: ReturnType<typeof evaluate>; rows: ReturnType<typeof ledger>; set: Settings; change: (cause: string, more: Partial<Settings>) => void; next: () => void;
}) {
  const [all, setAll] = useState(false);
  const [code, setCode] = useState("");
  const totals = bookTotals(rows, set);
  const m = movedHours(e.sorted);
  const moved = e.sorted.filter((l) => l.moved && (!code || l.charged === code));
  const types = [...new Set([...Object.keys(RULES), ...Object.keys(set.rules), ...e.sorted.map((l) => l.type)])].filter((t) => e.sorted.some((l) => l.type === t));
  const unsorted = e.sorted.filter((l) => l.unsorted);
  const shown = all ? moved : moved.slice(0, 12);
  return <>
    <h2>{m.toRun ? `${num(m.toRun)} hours were in the wrong book.` : "No run work was charged to enhancements."}</h2>
    <p>{m.toRun > 0 && "They were charged to enhancements, but their tickets kept the platform running. "}{m.toChange > 0 && `The other way round, ${num(m.toChange)} hours charged to run built something new.`}</p>
    {unsorted.length > 0 && <p className="warn">{count(unsorted.length, "line")} with {num(unsorted.reduce((a, l) => a + l.hours, 0))} hours have a ticket type without a rule. They stay where they were charged. Choose a rule for them below.</p>}
    <div className="scroll"><table className="stack">
      <thead><tr><th>Book</th><th className="r">Budget last quarter</th><th className="r">Cost as charged</th><th className="r">Cost as the tickets say</th><th className="r">Against the budget</th></tr></thead>
      <tbody>{totals.map((t) => <tr key={t.book}>
        <th scope="row"><i className={`dot ${t.book}`} />{t.book === "run" ? "Run" : "Change"}</th>
        <td className="r" data-label="Budget last quarter"><Amount label={`${t.book} budget`} prefix="$" value={t.budget} max={50000000} onChange={(n) => change(`The ${t.book} budget is now ${money(n)}.`, t.book === "run" ? { runBudget: n } : { changeBudget: n })} /></td>
        <td className="r" data-label="As charged">{money(t.charged)}</td><td className="r" data-label="As the tickets say"><b>{money(t.sorted)}</b></td>
        <td className="r" data-label="Against the budget">{t.gap > 0 ? <span className="badtext">{money(t.gap)} over</span> : `${money(-t.gap)} under`}</td></tr>)}</tbody>
    </table></div>
    <h3>Hours for each charge code</h3>
    <div className="scroll"><table>
      <thead><tr><th>Charge code</th><th className="r">As charged</th><th className="r">As the tickets say</th><th className="r">Difference</th></tr></thead>
      <tbody>{rows.map((r) => <tr key={r.code}><th scope="row"><i className={`dot ${r.book}`} />{r.code === "NONE" ? "" : `${r.code} `}{r.name}</th><td className="r">{num(r.charged)}</td><td className="r">{num(r.sorted)}</td><td className="r">{r.sorted > r.charged ? "+" : ""}{num(r.sorted - r.charged)}</td></tr>)}</tbody>
    </table></div>
    <h3>The rule for each ticket type</h3>
    <p>Change a rule and the whole plan is worked out again.</p>
    <div className="controls">
      {types.map((t) => <label key={t || "none"}>{t || "no type"}
        <select aria-label={`Rule for ${t || "no type"}`} value={Object.hasOwn(set.rules, t) ? set.rules[t] : ""} onChange={(x) => { const rules = { ...set.rules }; if (x.target.value) rules[t] = x.target.value as Rule; else delete rules[t]; change(`The rule for "${t || "no type"}" changed.`, { rules }); }}>
          <option value="">No rule: as charged</option><option value="run">Run</option><option value="change">Change</option><option value="warranty">Run, after the fix period</option>
        </select></label>)}
      <label>Fix period after a go-live, in weeks<Amount label="Fix period after a go-live, in weeks" value={set.warranty} max={26} onChange={(warranty) => change(`Fixes now belong to an item for ${count(warranty, "week")} after its go-live.`, { warranty })} /></label>
    </div>
    <h3>The lines that moved</h3>
    <div className="controls">
      <label>Charged to<select aria-label="Charged to" value={code} onChange={(x) => { setCode(x.target.value); setAll(false); }}><option value="">all codes</option>{[...new Set(e.sorted.filter((l) => l.moved).map((l) => l.charged))].sort().map((c) => <option key={c}>{c}</option>)}</select></label>
      <button disabled={!moved.length} onClick={() => download("moved-hours.csv", [["Week", "Person", "Ticket", "Type", "Hours", "Charged to", "Belongs to", "Reason"], ...moved.map((l) => [l.week, l.person, l.ticket, l.type, l.hours, l.charged, l.to, l.reason])])}>Download these lines for finance</button>
    </div>
    <div className="scroll"><table className="stack">
      <thead><tr><th>Week</th><th>Person</th><th>Ticket</th><th className="r">Hours</th><th>Charged to</th><th>Belongs to</th><th className="wide">Why</th></tr></thead>
      <tbody>{shown.map((l, n) => <tr key={n}><td data-label="Week">{l.week}</td><td data-label="Person">{l.person}</td><td data-label="Ticket">{l.ticket} {l.type}</td><td className="r" data-label="Hours">{num(l.hours)}</td><td data-label="Charged to">{l.charged}</td><td data-label="Belongs to">{l.to === "RUN" ? "Run" : l.to === "NONE" ? "No approved item" : l.to}</td><td data-label="Why">{l.reason}</td></tr>)}
        {!moved.length && <tr><td colSpan={7}>No line moved.</td></tr>}</tbody>
    </table></div>
    <p className="next">{moved.length > shown.length && <button onClick={() => setAll(true)}>Show all {moved.length} lines</button>}{s.sorted && <button className="main" onClick={next}>Find a way out</button>}</p>
  </>;
}

function Note({ text, s, sign, ok, csv }: { text: string; s: State; sign: (t: string) => void; ok: boolean; csv: () => void }) {
  const [copied, setCopied] = useState("");
  const shown = text.split("\n\n");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); }
    catch { setCopied("This browser does not allow copying. Select the text by hand."); }
  };
  const same = s.signed?.text === text;
  return <>
    <h2>{same ? "Signed. Copy the text for the executive team." : "The note for the executive team"}</h2>
    <p>{same ? `Signed on ${s.signed!.at}. If a later change moves a date, every screen says so.` : ok ? "The text is put together from the plan. Sign it to keep these dates; later changes are then compared with them." : "This way out has open faults or is above your limit. You can still sign it. The note names them."}</p>
    <article className="note">{shown.map((part, n) => { const [head, ...lines] = part.split("\n"); return <section key={n}><h3>{head[0] + head.slice(1).toLowerCase()}</h3>{lines.length > 1 ? <ul>{lines.map((l) => <li key={l}>{l}</li>)}</ul> : <p>{lines[0]}</p>}</section>; })}</article>
    <p className="next">
      <button className="main" disabled={same} onClick={() => sign(text)}>{same ? "Signed" : s.signed ? "Sign the new version" : "Sign this decision"}</button>
      <button onClick={copy}>Copy the text</button><button onClick={csv}>Download the new dates</button>
      <span role="status">{copied}</span>
    </p>
    {s.signed && !same && <details><summary>What you signed on {s.signed.at}</summary><pre>{s.signed.text}</pre></details>}
  </>;
}

function Own({ s, use }: { s: State; use: (t: Texts) => void }) {
  const [texts, setTexts] = useState<Texts>(s.texts);
  const [errors, setErrors] = useState<string[]>([]);
  useEffect(() => { setTexts(s.texts); setErrors([]); }, [s.texts]);
  const problem = useRef<HTMLDivElement>(null);
  useEffect(() => { problem.current?.scrollIntoView({ block: "center" }); }, [errors]);
  const load = async (k: keyof Texts, f: File | undefined) => {
    if (!f) return;
    if (f.size > 1_000_000) return setErrors([`${f.name} is larger than 1 MB. Export one quarter only.`]);
    const text = await f.text();
    if (text.includes("\0")) return setErrors([`${f.name} is not a text file. Save the sheet as CSV first.`]);
    setErrors([]);
    setTexts((t) => ({ ...t, [k]: text }));
  };
  const check = () => { const r = readAll(texts); setErrors(r.errors); if (r.data) use(texts); };
  const parts: [keyof Texts, string, string][] = [
    ["people", "People", "Kind is employee or contractor. Last week is the last week of a contract; leave it empty for the whole quarter."],
    ["work", "Work", "State is open or shipped. Needs lists skills and the hours left, such as Integration 40; Development 90. After names an item that must be live first."],
    ["log", "Time log", "One line for each person, ticket and week of last quarter. Charged to is RUN or a code from the Work table. About is the item a ticket is about, if you know it."],
  ];
  return <>
    <h2>Use your own tables</h2>
    <p>Paste from a spreadsheet or open a CSV file. The tables stay in this browser; nothing is sent to the server. The first line names the columns.</p>
    {errors.length > 0 && <div ref={problem} className="warn" role="alert"><b>Nothing was changed. Please correct this first:</b><ul>{errors.map((x) => <li key={x}>{x}</li>)}</ul></div>}
    {parts.map(([k, name, help]) => <div key={k} className="own">
      <h3>{name}</h3><p className="tiny">{help}</p>
      <textarea aria-label={name} spellCheck={false} rows={k === "log" ? 10 : 8} value={texts[k]} onChange={(x) => setTexts({ ...texts, [k]: x.target.value })} />
      <label className="file">Open a CSV file for {name}<input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain" onChange={(x) => { void load(k, x.target.files?.[0]); x.target.value = ""; }} /></label>
    </div>)}
    <p className="next"><button className="main" onClick={check}>Check and use these tables</button></p>
  </>;
}
