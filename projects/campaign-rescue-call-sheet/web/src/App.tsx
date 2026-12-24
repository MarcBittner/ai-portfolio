import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { changes, count, decide, headline, hours, money, percent, teamBrief } from "./advice";
import { COLUMNS, readCsv, writeCsv } from "./csv";
import { showDate } from "./dates";
import { Detail } from "./Detail";
import { daysLeft, forecast, optimise, waitCost } from "./engine";
import { CopyButton, DateField, NumberField } from "./Fields";
import { fresh, load, save, type Saved } from "./store";
import type { Campaign, Option, Portfolio, Rules, Team } from "./types";

function Landing({ c, o }: { c: Campaign; o: Option }) {
  const wide = (n: number) => `${Math.min(100, (n / c.target / 1.25) * 100)}%`;
  return (
    <div className="landing">
      <div className="bar" aria-hidden="true">
        <i className={o.forecast < c.target ? "short" : "ok"} style={{ width: wide(Math.min(o.forecast, o.after)) }} />
        {o.after > o.forecast && <i className="gain" style={{ width: `calc(${wide(o.after)} - ${wide(o.forecast)})` }} />}
        <b />
      </div>
      <span>{percent(o.forecast, c.target)}%{percent(o.after, c.target) !== percent(o.forecast, c.target) && <> → <strong>{percent(o.after, c.target)}%</strong></>}</span>
    </div>
  );
}

function RulesPanel({ rules, onChange }: { rules: Rules; onChange: (r: Rules) => void }) {
  const set = (change: Partial<Rules>) => onChange({ ...rules, ...change });
  const work = (["Paid", "Content", "Creator"] as const).flatMap((w) => [
    <NumberField key={`${w}d`} label={`${w}: time to make`} unit="working days" value={rules.work[w].days} max={90} whole onChange={(n) => set({ work: { ...rules.work, [w]: { ...rules.work[w], days: n } } })} />,
    <NumberField key={`${w}h`} label={`${w}: team hours`} value={rules.work[w].hours} max={500} onChange={(n) => set({ work: { ...rules.work, [w]: { ...rules.work[w], hours: n } } })} />,
  ]);
  return (
    <section className="panel">
      <h2>House rules</h2>
      <div className="fields">
        {work}
        <NumberField label="Shortest useful run" unit="days live" value={rules.minLiveDays} min={1} max={60} whole onChange={(minLiveDays) => set({ minLiveDays })} />
        <NumberField label="Move money only if cheaper by" unit="%" value={Math.round(rules.minSaving * 100)} max={95} onChange={(n) => set({ minSaving: n / 100 })} />
        <NumberField label="Lost when hours are lent" unit="%" value={Math.round(rules.handoverLoss * 100)} max={95} onChange={(n) => set({ handoverLoss: n / 100 })} />
        <NumberField label="Fee gap an hour must close" unit="$" value={rules.hourFloor} max={100000} onChange={(hourFloor) => set({ hourFloor })} />
        <NumberField label="Weight of what can wait a week" unit="%" value={Math.round(rules.laterWeight * 100)} max={100} onChange={(n) => set({ laterWeight: n / 100 })} />
      </div>
    </section>
  );
}

function DataPanel({ p, onLoad }: { p: Portfolio; onLoad: (p: Portfolio) => void }) {
  const [text, setText] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const read = (s: string) => {
    setText(s);
    const result = readCsv(s, p);
    setErrors(result.errors);
    if (result.portfolio) onLoad(result.portfolio);
  };
  const file = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 1e6) { setErrors(["The file is larger than 1 MB. A call sheet is one row per lane."]); return; }
    read(await f.text());
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob(["\ufeff", writeCsv(p)], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "call-sheet.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="panel">
      <h2>Your own campaigns</h2>
      <p>Download this sheet, put your numbers in with a spreadsheet, and load it again. One row per lane, campaign columns repeated. Your numbers stay in this browser; the server never receives them.</p>
      <div className="buttons">
        <button onClick={download}>Download this sheet as CSV</button>
        <label className="file">Choose a CSV file<input type="file" accept=".csv,.txt,text/csv,text/plain" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
      </div>
      <label className="field paste"><span>Or paste the rows, with the column names on top</span>
        <textarea rows={5} value={text} spellCheck={false} placeholder={COLUMNS.join(",")} onChange={(e) => setText(e.target.value)} /></label>
      <button onClick={() => read(text)}>Load pasted rows</button>
      {errors.length > 0 && (
        <div className="problem" role="alert"><strong>Nothing was loaded. {errors.length} to fix:</strong>
          <ul>{errors.slice(0, 12).map((e) => <li key={e}>{e}</li>)}</ul>{errors.length > 12 && <p>and {errors.length - 12} more</p>}</div>
      )}
    </section>
  );
}

export function App() {
  const [state, setState] = useState<Saved>(() => load(localStorage));
  const [panel, setPanel] = useState<"" | "data" | "rules">("");
  const jump = useRef(false);
  const { portfolio: p, pins, approved, selected = "" } = state;
  const setSelected = (id: string) => setState((s) => ({ ...s, selected: id }));

  useEffect(() => save(localStorage, state), [state]);
  useEffect(() => {
    if (jump.current) document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" });
    jump.current = false;
  }, [selected, state]);

  const plan = useMemo(() => optimise(p, pins), [p, pins]);
  const sheet = useMemo(() => p.campaigns.map((c) => {
    const o = plan.choices[c.id];
    return { c, o, d: decide(c, o, p), wait: waitCost(c, p.rules, p.callDate) };
  }).sort((a, b) => b.wait - a.wait || forecast(a.c, p.callDate) / a.c.target - forecast(b.c, p.callDate) / b.c.target), [p, plan]);
  const head = useMemo(() => headline(p, plan), [p, plan]);
  const log = useMemo(() => (approved ? changes(approved, p, plan, pins) : null), [approved, p, plan, pins]);
  // Plans once more per team, so it follows typing instead of holding it up.
  const settled = useDeferredValue(useMemo(() => ({ p, pins, value: plan.value }), [p, pins, plan]));
  const spare = useMemo(() => settled.p.teams.map((t) => {
    const teams = settled.p.teams.map((x) => (x.name === t.name ? { ...x, freeHours: x.freeHours + 10 } : x));
    return { team: t.name, value: optimise({ ...settled.p, teams }, settled.pins).value - settled.value };
  }).sort((a, b) => b.value - a.value)[0], [settled]);

  const current = sheet.find((x) => x.c.id === selected) ?? sheet[0];
  const set = (change: Partial<Portfolio>) => setState((s) => ({ ...s, portfolio: { ...s.portfolio, ...change } }));
  const editCampaign = (id: string, change: Partial<Campaign>) => {
    setSelected(id); // the edit can change the ranking, and the campaign on screen must stay
    setState((s) => ({ ...s, portfolio: { ...s.portfolio, campaigns: s.portfolio.campaigns.map((c) => (c.id === id ? { ...c, ...change } : c)) } }));
  };
  const setPin = (id: string, key: string | null) => setState((s) => {
    const { [id]: _, ...rest } = s.pins;
    return { ...s, pins: key ? { ...rest, [id]: key } : rest };
  });
  const before = approved?.portfolio.campaigns.find((c) => c.id === current.c.id);
  const edited = !!before && JSON.stringify(before) !== JSON.stringify(current.c);
  const editTeam = (name: string, change: Partial<Team>) => set({ teams: p.teams.map((t) => (t.name === name ? { ...t, ...change } : t)) });
  const approve = () => setState((s) => ({ ...s, approved: { portfolio: p, choices: plan.choices } }));
  const open = (id: string) => { jump.current = true; setSelected(id); if (id === current.c.id) document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" }); };
  const nameOf = (id: string) => p.campaigns.find((c) => c.id === id)?.name ?? id;
  const live = Object.keys(pins).filter((id) => p.campaigns.some((c) => c.id === id) && !plan.brokenPins.includes(id));
  const short = plan.shortBy > 0;

  return (
    <main>
      <header className="top">
        <div><p className="eyebrow">Campaign rescue call sheet · invented clients</p>
          <DateField label="Weekly call on" value={p.callDate} onChange={(callDate) => set({ callDate })} /></div>
        <nav>
          <button className="quiet" aria-expanded={panel === "data"} onClick={() => setPanel(panel === "data" ? "" : "data")}>Use my campaigns</button>
          <button className="quiet" aria-expanded={panel === "rules"} onClick={() => setPanel(panel === "rules" ? "" : "rules")}>House rules</button>
          <button className="quiet" onClick={() => { setState(fresh()); setPanel(""); }}>Reset sample data</button>
        </nav>
      </header>

      {panel === "rules" && <RulesPanel rules={p.rules} onChange={(rules) => set({ rules })} />}
      {panel === "data" && <DataPanel p={p} onLoad={(portfolio) => { setState({ portfolio, pins: {}, approved: null }); setPanel(""); }} />}

      <section className="lead">
        <p className="purpose">For the person who runs several client teams. It shows which campaigns to step into this week, what to move, and the last day it still helps.</p>
        <h1>
          {head.missing ? <>{head.missing} of {head.total} campaigns will miss the goal the client pays for.{head.reportedGreen > 0 && <> <mark>{head.reportedGreen} of them {head.reportedGreen === 1 ? "is" : "are"} reported green.</mark></>}</>
            : head.total === 1 ? <>The campaign lands on the goal the client pays for.</> : <>All {head.total} campaigns land on the goal the client pays for.</>}
        </h1>
        <p>
          {head.rescued > 0 && <>Step into <strong>{head.rescued}</strong> this week and close <strong>{money(plan.value)}</strong> of the fee gap. </>}
          {head.waitCost > 0 && <>Leave every decision until next Monday and fixes worth <strong>{money(head.waitCost)}</strong> are gone. </>}
          {head.tooLate > 0 && <>{head.tooLate} {head.tooLate === 1 ? "is" : "are"} too late to change.</>}
          {head.missing > 0 && !head.rescued && !head.waitCost && !head.tooLate && "No move that your house rules allow would help this week."}
        </p>
        <p className="hint">Fee gap: the client's annual fee times the share of the target that is missing. It weighs clients against each other. It is not a forecast of lost revenue.</p>
        <div className="buttons">
          <button className="primary" disabled={short} onClick={approve}>{log?.rows.length ? "Approve the new plan" : approved ? "Plan approved" : "Approve this plan"}</button>
          <CopyButton text={teamBrief(p, plan)} label="Copy brief for the directors" />
        </div>
        {!approved && !short && <p className="hint">Approve the plan, then open a campaign and make its client slower to approve. The sheet plans again and says what changed.</p>}
        {approved && !log?.rows.length && <p className="notice" role="status">Approved. Now open a campaign and press “Client needs 3 more days to approve”. If a decision no longer holds, you will see it here.</p>}
      </section>

      {(short || plan.brokenPins.length > 0) && (
        <section className="problem" role="alert">
          {short && <>
            <strong>Your own choices need {hours(plan.shortBy)} more than the teams have, even with lending.</strong>
            <p>Add hours to a team below, or give one of these back to the sheet:</p>
            <div className="buttons">{live.map((id) => <button key={id} onClick={() => setPin(id, null)}>Let the sheet decide {nameOf(id)}</button>)}</div>
          </>}
          {plan.brokenPins.map((id) => (
            <p key={id}><strong>Your choice for {nameOf(id)} is no longer possible</strong> with these dates and numbers, so the sheet decided instead. <button className="quiet" onClick={() => setPin(id, null)}>Clear my choice</button></p>
          ))}
        </section>
      )}

      {log && log.rows.length > 0 && (
        <section className="changes" id="changes">
          <h2>What changed since you approved the plan</h2>
          <p>The approved plan closed <strong>{money(log.approvedThen)}</strong>. {Math.abs(log.approvedNow - log.approvedThen) >= 1 && <>With today's numbers it closes <strong>{money(log.approvedNow)}</strong>. </>}{short ? "The new choices do not fit the hours yet." : <>The new plan closes <strong>{money(log.replanned)}</strong>.</>}</p>
          <div className="scroll"><table className="stack">
            <thead><tr><th>Campaign</th><th>Approved</th><th>Now</th><th>Because</th></tr></thead>
            <tbody>{log.rows.map((r) => <tr key={r.id}><th scope="row">{r.name}</th><td data-label="Approved"><s>{r.was}</s></td><td data-label="Now">{r.now}</td><td data-label="Because">{r.because}</td></tr>)}</tbody>
          </table></div>
        </section>
      )}

      <section>
        <div className="scroll">
          <table className="sheet stack">
            <thead><tr><th>Campaign</th><th>Date</th><th>Director says</th><th className="wide">Lands at, of goal</th><th>Decide by</th><th>Cost of waiting a week</th><th className="wide">Decision this week</th></tr></thead>
            <tbody>
              {sheet.map(({ c, o, d, wait }) => (
                <tr key={c.id} className={`${d.kind} ${c.id === current.c.id ? "selected" : ""}`} onClick={() => open(c.id)}>
                  <th scope="row"><button className="link" onClick={(e) => { e.stopPropagation(); open(c.id); }}>{c.name}</button><small>{c.client} · {c.team}</small></th>
                  <td className="nowrap" data-label="Date">{showDate(c.release)}<small>{daysLeft(c, p.callDate)} days</small></td>
                  <td data-label="Director says"><span className={`rag ${c.status}`}>{c.status}</span><small>views {c.viewsTrend > 0 ? "+" : ""}{c.viewsTrend}%</small></td>
                  <td data-label="Lands at, of goal"><Landing c={c} o={o} /><small>{c.goal}</small></td>
                  <td className="nowrap" data-label="Decide by">{d.lastDay ? showDate(d.lastDay) : d.kind === "late" || d.kind === "over" ? "passed" : "–"}</td>
                  <td className={wait >= 1 ? "cost" : ""} data-label="Cost of waiting a week">{wait >= 1 ? money(wait) : "none"}</td>
                  <td data-label="Decision this week">{d.text}{pins[c.id] && !plan.brokenPins.includes(c.id) && <small>your choice</small>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Where the hours come from</h2>
        <p className="hint">Client money never crosses to another client. Team hours can, and {Math.round(p.rules.handoverLoss * 100)}% of lent hours are lost to the handover.</p>
        <div className="scroll">
          <table className="teams stack">
            <thead><tr><th>Team</th><th>Free hours this week</th><th>Freed by stopping work</th><th>Needed for rescues</th><th>Lends</th><th>Borrows (useful hours)</th></tr></thead>
            <tbody>
              {plan.teams.map((t) => (
                <tr key={t.name}>
                  <th scope="row">{t.name}</th>
                  <td data-label="Free hours this week"><NumberField bare label={`Free hours, ${t.name}`} value={t.free} max={10000} onChange={(freeHours) => editTeam(t.name, { freeHours })} /></td>
                  <td data-label="Freed by stopping work">{t.freed ? hours(t.freed) : "–"}</td><td data-label="Needed for rescues">{t.setup ? hours(t.setup) : "–"}</td>
                  <td data-label="Lends">{t.lends ? hours(t.lends) : "–"}</td><td data-label="Borrows (useful hours)">{t.borrows ? hours(t.borrows) : "–"}{t.short > 0 && <strong className="cost"> {hours(t.short)} short</strong>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!short && spare && <p className="hint">{spare.value >= 1 ? <>Ten freelance hours for <strong>{spare.team}</strong> would close another <strong>{money(spare.value)}</strong> this week.</> : "Ten freelance hours for any one team would close nothing more this week."}</p>}
      </section>

      <Detail key={current.c.id} c={current.c} o={current.o} p={p} pin={pins[current.c.id]} changed={log?.rows.length ?? 0} edited={edited}
        edit={(change) => editCampaign(current.c.id, change)} setPin={(key) => setPin(current.c.id, key)} />

      <footer>All clients, titles and numbers are invented: {count(p.campaigns.reduce((s, c) => s + c.lanes.length, 0))} lanes in {p.campaigns.length} campaigns. Weekends are skipped, public holidays are not.</footer>
    </main>
  );
}
