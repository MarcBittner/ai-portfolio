import { useEffect, useMemo, useRef, useState } from "react";
import { readTables, writeTables, type Fault, type TableName, type Tables } from "./csv";
import { decide, movesBetween, thinnest, waysOut } from "./engine";
import { afterCosts, list, lostTo, money, moveLine, num, room, roomTotal, shortLine, totals } from "./explain";
import { Decisions } from "./Decisions";
import { NumberField } from "./fields";
import { LostTime } from "./LostTime";
import { Note } from "./Note";
import { forget, keepLocks, LIMITS, recall, remember, sampleState, save, type State } from "./store";
import { YourData } from "./YourData";

const TABS = [
  { id: "decisions", label: "Decisions" },
  { id: "lost-time", label: "Lost time" },
  { id: "note", label: "Note to the CEO" },
  { id: "data", label: "Your data" },
] as const;
type Tab = (typeof TABS)[number]["id"];
const tabNow = (): Tab => TABS.find((t) => t.id === location.hash.slice(1))?.id ?? "decisions";

export type Change = (text: string, next: State) => void;

export function App() {
  const [state, setState] = useState<State>(() => recall() ?? sampleState());
  const [last, setLast] = useState<{ text: string; before: State } | null>(null);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [open, setOpen] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ tables: Tables; faults: Fault[] } | null>(null);
  const [table, setTable] = useState<TableName>("work");

  useEffect(() => {
    const go = () => setTab(tabNow());
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);
  useEffect(() => remember(state), [state]);

  const { data, locks } = state;
  const c = useMemo(() => decide(data, locks), [data, locks]);
  const before = useMemo(() => (last ? decide(last.before.data, last.before.locks) : null), [last]);
  const ways = useMemo(() => (c.plan.ok ? [] : waysOut(data, locks)), [c, data, locks]);
  const t = totals(data, c);
  const count = (k: string) => c.calls.filter((x) => x.call === k).length;

  const change: Change = (text, next) => { setLast({ text, before: state }); setState(next); };
  const show = (to: Tab) => { if (tabNow() !== to) location.hash = to; };
  const reset = () => { forget(); setLast(save(state) === save(sampleState()) ? null : { text: "The sample data is back.", before: state }); setState(sampleState()); setDraft(null); setOpen(null); show("decisions"); };
  const engineers = (name: string, n: number) => change(
    `${name} went from ${data.teams.find((x) => x.name === name)!.engineers} to ${n} engineers.`,
    { data: { ...data, teams: data.teams.map((x) => (x.name === name ? { ...x, engineers: n } : x)) }, locks });
  const setting = (key: keyof typeof LIMITS, label: string) => (
    <label key={key}>
      <span>{label}</span>
      <NumberField label={label} value={data.settings[key]} min={LIMITS[key][0]} max={LIMITS[key][1]}
        onChange={(n) => change(`${label}: ${num(data.settings[key])} became ${num(n)}.`, { data: { ...data, settings: { ...data.settings, [key]: n } }, locks })} />
    </label>
  );

  // The walk follows whatever data is loaded: the biggest claim that has to wait, the pilot that counts most, the team with nobody to spare.
  const wait = data.work.filter((w) => !["fund", "span", "nofit"].includes(c.calls.find((x) => x.name === w.name)!.call)).sort((a, b) => b.claim - a.claim)[0];
  const pilot = data.work.filter((w) => w.evidence === "pilot").sort((a, b) => c.model.counted[b.name] - c.model.counted[a.name])[0];
  const thin = useMemo(() => (c.plan.ok ? thinnest(data, locks) : null), [c, data, locks]);
  // The button stays in its place while the plan is broken, so a second quick press does not land on the next one.
  const lastThin = useRef<string | null>(null);
  if (c.plan.ok) lastThin.current = thin;
  const lose = lastThin.current;
  const tabs = useRef<HTMLElement>(null);
  const readNote = () => { show("note"); setTimeout(() => tabs.current?.scrollIntoView({ block: "start", behavior: "smooth" }), 60); };
  const visit = (name: string) => {
    show("decisions");
    setOpen(name);
    setTimeout(() => document.getElementById(`work-${name}`)?.scrollIntoView({ block: "start", behavior: "smooth" }), 60);
  };

  const nextRoom = roomTotal(c.shown.rooms[1]);
  const moves = before ? movesBetween(data, before.shown.slots, c.shown.slots) : [];
  const parts = [
    count("fund") && `funds ${count("fund")} now`, count("span") && `starts ${count("span")} that runs into next quarter`,
    count("next") && `funds ${count("next")} next quarter`, count("hold") && `holds ${count("hold")}`, count("stop") && `stops ${count("stop")}`,
    count("other") && `turns down ${count("other")} for a better design`,
  ].filter(Boolean) as string[];

  return (
    <>
      <header>
        <div className="bar">
          <strong>Fund, hold or stop desk</strong>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
        <h1>Which technology work gets this quarter's engineers, and what does each yes cost?</h1>
        <p className="for">For the head of technology at a small business funder, before the Monday meeting with the CEO. The company is invented.</p>
      </header>

      <main className={last ? "noted" : ""}>
        <section className="headline" aria-live="polite">
          <p>
            Leaders asked for <b>{num(t.asked)}</b> engineer-weeks this quarter. After keeping systems running and handling incidents, the teams have <b>{num(t.have)}</b>.{" "}
            {c.plan.ok ? <>The best plan {list(parts) || "does nothing"}. It is worth <b>{money(c.plan.value)}</b> over {data.settings.horizon * 3} months, {afterCosts(data)}.</> : <b className="bad">No plan keeps every fixed date and promise.</b>}
          </p>
          {c.plan.ok && !c.plan.exact && <p className="bad">There were too many combinations to search them all. This is the best plan found, and a better one may exist.</p>}
        </section>

        <nav className="walk" aria-label="Walk through it">
          <span>Start here</span>
          {wait && <button onClick={() => visit(wait.name)}>{wait.sponsor ? `${wait.sponsor} wants "${wait.name}"` : `See why "${wait.name}" waits`}</button>}
          {pilot && <button onClick={() => visit(pilot.name)}>Check the AI pilot's numbers</button>}
          {lose && <button disabled={!thin} onClick={() => { if (!thin) return; show("decisions"); engineers(thin, data.teams.find((x) => x.name === thin)!.engineers - 2); scrollTo({ top: 0, behavior: "smooth" }); }}>Lose two {lose} engineers</button>}
          <button onClick={readNote}>Read the note to the CEO</button>
        </nav>

        {!c.plan.ok && (
          <section className="broken" role="alert">
            <h2>The plan breaks</h2>
            <p>{c.short.length ? shortLine(c.short) : "Two things that are fixed or promised exclude each other."}</p>
            {ways.length ? <>
              <p>Each way out below was planned again and works. The figure is what the whole plan is then worth.</p>
              <div className="ways">{ways.map((w) => (
                <button key={w.label} onClick={() => change(`${w.label}.`, { data: w.data, locks: w.locks })}>{w.label}<b>{w.exact ? "" : "at least "}{money(w.value)}</b></button>
              ))}</div>
            </> : <p>No single move of up to five engineers, no contract of up to ten, no later date and no released promise mends this alone. Change two things, or undo.</p>}
          </section>
        )}

        {last && before && (
          <section className={tab === "decisions" ? "changed stick" : "changed"} aria-live="polite">
            <div>
              <b>{last.text}</b>{" "}
              {c.plan.ok && before.plan.ok && (Math.abs(c.plan.value - before.plan.value) < 500 ? "The plan is worth the same." : `The plan is now worth ${money(Math.abs(c.plan.value - before.plan.value))} ${c.plan.value > before.plan.value ? "more" : "less"}.`)}
              {moves.length > 0 ? <ul>{moves.map((m) => <li key={m.name}>{moveLine(m)}</li>)}</ul> : " No work moved."}
            </div>
            <div className="buttons">
              <button onClick={() => { setState(last.before); setLast(null); }}>Undo</button>
              <button className="quiet" onClick={() => setLast(null)}>Close</button>
            </div>
          </section>
        )}

        <nav className="tabs" aria-label="Pages" ref={tabs}>
          {TABS.map((x) => <a key={x.id} href={`#${x.id}`} aria-current={tab === x.id ? "page" : undefined}>{x.label}</a>)}
        </nav>

        {tab === "decisions" && (
          <div className="split">
            <Decisions state={state} c={c} open={open} setOpen={setOpen} change={change} />
            <aside>
              <h2>Engineer-weeks this quarter</h2>
              <div className="scroll"><table>
                <thead><tr><th>Team</th><th>People</th><th>Asked</th><th>Have</th><th>Used</th></tr></thead>
                <tbody>{data.teams.map((x) => (
                  <tr key={x.name}>
                    <th>{x.name}</th>
                    <td><NumberField label={`Engineers in ${x.name}`} value={x.engineers} min={0} max={1000} onChange={(n) => engineers(x.name, n)} /></td>
                    <td className={t.want[x.name] > c.shown.rooms[0][x.name] ? "bad" : ""}>{num(t.want[x.name])}</td>
                    <td>{num(room(c.shown.rooms[0][x.name]))}</td>
                    <td>{num(c.shown.used[0][x.name])}</td>
                  </tr>
                ))}</tbody>
              </table></div>
              <p className="small">Have = people × {num(data.settings.weeksPerEngineer)} weeks, less keeping systems running, less incidents. Incidents took {list(data.teams.map((x) => `${num(lostTo(data, x.name))} from ${x.name}`))}.</p>
              {nextRoom > t.have + 0.05 && <p className="small">Next quarter the same teams have {num(nextRoom)}, because of the repairs done now.</p>}
              <h2>Assumptions</h2>
              <div className="fields">
                <label>
                  <span>Judge value over</span>
                  <select value={data.settings.horizon} onChange={(e) => {
                    const horizon = Number(e.target.value) as 4 | 8;
                    change(`Value is now judged over ${horizon * 3} months.`, { data: { ...data, settings: { ...data.settings, horizon } }, locks });
                  }}><option value={4}>12 months</option><option value={8}>24 months</option></select>
                </label>
                {setting("estimatePct", "Count unmeasured claims at, %")}
                {setting("stopCost", "Lost per hour funding is stopped, $")}
                {setting("weekCost", "Cost of an engineer-week, $")}
                {setting("weeksPerEngineer", "Working weeks per engineer a quarter")}
                {setting("logWeeks", "Weeks the incident log covers")}
                {setting("contract", "Contract engineers, $ in total")}
              </div>
            </aside>
          </div>
        )}
        {tab === "lost-time" && <LostTime data={data} c={c} />}
        {tab === "note" && <Note data={data} c={c} />}
        {tab === "data" && (
          <YourData
            tables={draft?.tables ?? writeTables(data)} faults={draft?.faults ?? []} edited={draft !== null} table={table} setTable={setTable}
            edit={(tables) => setDraft({ tables, faults: [] })} discard={() => setDraft(null)}
            use={(tables) => {
              const r = readTables(tables, data.settings);
              if (!r.ok) { setDraft({ tables, faults: r.errors }); return false; }
              change("The tables were replaced.", { data: r.data, locks: keepLocks(r.data, locks) });
              setDraft(null); setOpen(null); show("decisions"); scrollTo({ top: 0 });
              return true;
            }} />
        )}
      </main>
      <footer>Everything is worked out in this browser. What you type or load is kept here until you press Reset sample data, and is never sent anywhere.</footer>
    </>
  );
}
