import { useCallback, useEffect, useMemo, useState } from "react";
import { buildEstate, type Estate } from "./core/estate";
import type { NightOption, nightOptions } from "./core/night";
import { mondayDate } from "./core/pack";
import { fewestWeekends, MAX_WEEKENDS, type Conflict } from "./core/planner";
import { review, PATHS, STEP_COST, type Config, type Path, type Waves } from "./core/rules";
import { cancel, run, type SizeRow } from "./jobs";
import { DeskSize, Files, LeftOut, Night, OwnExport, Stops } from "./Panels";
import { FIRST_FRIDAY, SAMPLE, SAMPLE_CONFIG, SAMPLE_DOMAIN } from "./sample";
import { day, WaveMap } from "./WaveMap";

const sampleEstate = buildEstate(SAMPLE);
const fileWaves = (e: Estate): Waves | null =>
  e.mailboxes.every((m) => m.fileWave !== null) ? Object.fromEntries(e.mailboxes.map((m) => [m.address, m.fileWave!])) : null;

const TABS = ["Split access", "Move night", "Files for a weekend", "Desk size", "Left out", "Your own export"] as const;
type Tab = (typeof TABS)[number];
export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function App() {
  const [estate, setEstate] = useState(sampleEstate);
  const [cfg, setCfg] = useState<Config>(SAMPLE_CONFIG);
  const [planned, setPlanned] = useState<Waves | null>(null);
  const [view, setView] = useState<"file" | "planned">("file");
  const [firstFriday, setFirstFriday] = useState(FIRST_FRIDAY);
  const [domain, setDomain] = useState(SAMPLE_DOMAIN);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [tab, setTab] = useState<Tab>("Split access");
  const [selected, setSelected] = useState<string | null>(null);
  const [night, setNight] = useState<ReturnType<typeof nightOptions> | null>(null);
  const [sizes, setSizes] = useState<SizeRow[]>([]);

  const given = useMemo(() => fileWaves(estate), [estate]);
  const waves = view === "planned" && planned ? planned : given;
  const now = useMemo(() => (waves ? review(estate, cfg, waves) : null), [estate, cfg, waves]);
  const fail = useCallback(() => { setBusy(""); setNote("The planner stopped before it finished. Nothing was changed. Try the same step again."); }, []);

  const replan = useCallback((e: Estate, next: Config, start: Waves | null, before: number | null) => {
    setCfg(next);
    setNight(null);
    setSizes([]);
    setBusy("Looking for the best weekends");
    run({ type: "plan", estate: e, cfg: next, start: start ?? undefined }, (a) => {
      if (a.type !== "plan") return;
      setBusy("");
      setConflicts(a.solution.conflicts);
      if (!a.solution.waves) return setNote("");
      const cost = review(e, next, a.solution.waves).cost;
      setPlanned(a.solution.waves);
      setView("planned");
      setNote(before === null ? "" : `Planned again: ${cost.toFixed(1)} access-days lost, against ${before.toFixed(1)} before this change.`);
    }, fail);
  }, [fail]);

  /** A changed rule replans at once, but the department plan is only checked against it, never altered. */
  const change = (patch: Partial<Config>, force = false) => {
    const next = { ...cfg, ...patch };
    if (view === "planned" || force || !given) return replan(estate, next, planned ?? given, now?.cost ?? null);
    cancel();
    setBusy("");
    setCfg(next);
    setPlanned(null);
    setConflicts([]);
    setNight(null);
    setSizes([]);
  };

  const load = (e: Estate, next: Config, newDomain: string) => {
    cancel();
    setBusy(""); setNote(""); setConflicts([]); setNight(null); setSizes([]); setSelected(null); setPlanned(null);
    setEstate(e); setCfg(next); setDomain(newDomain); setFirstFriday(FIRST_FRIDAY);
    setView("file");
    setTab("Split access");
    if (!fileWaves(e)) replan(e, next, null, null);
  };
  const loadOwn = (e: Estate) => {
    const people = e.mailboxes.filter((m) => m.kind === "User").length;
    const next: Config = { ...SAMPLE_CONFIG, blackouts: [], weekends: 1, pilot: Math.max(20, Math.ceil(people / 10)), later: Math.max(30, Math.ceil(people / 6)) };
    next.weekends = Math.max(fewestWeekends(e, next), ...e.mailboxes.map((m) => m.fileWave ?? 1));
    load(e, next, "your-tenant.onmicrosoft.us");
  };
  const reset = () => load(sampleEstate, SAMPLE_CONFIG, SAMPLE_DOMAIN);

  const askNight = (failed: string[]) => {
    if (!waves) return;
    setNote("");
    setBusy("Following each choice to the last weekend");
    run({ type: "night", estate, cfg, waves, failed }, (a) => { if (a.type === "night") { setNight(a.result); setBusy(""); } }, fail);
  };
  const applyNight = (o: NightOption) => {
    if (!o.waves) return;
    const extra = o.cfg.weekends - cfg.weekends;
    setCfg(o.cfg); setPlanned(o.waves); setView("planned"); setNight(null); setSizes([]); setConflicts([]);
    setNote(`Weekend ${cfg.next} is done. ${o.held.length ? `${count(o.held.length, "mailbox", "mailboxes")} held back. The later weekends are planned again${extra > 0 ? `, with ${count(extra, "extra weekend")}` : ""}.` : "Everything moved."}`);
  };
  const askSizes = () => {
    if (!waves) return;
    setSizes([]);
    setNote("");
    setBusy("Planning each desk size");
    run({ type: "sizes", estate, cfg, waves, regrouped: view === "planned" }, (a) => { if (a.type === "size") { setSizes((s) => [...s, a.row]); if (a.last) setBusy(""); } }, fail);
  };
  const useSize = (r: SizeRow) => {
    if (!r.waves) return;
    const all = estate.mailboxes.filter((m) => m.kind === "User" && !(m.address in cfg.done)).length;
    setCfg({ ...cfg, later: r.later, pilot: r.later >= all ? all : cfg.pilot, weekends: r.weekends });
    setPlanned(r.waves); setView("planned"); setSizes([]); setNight(null); setConflicts([]);
    setNote(`Now planned for ${r.later} people a weekend: ${r.cost.toFixed(1)} access-days lost.`);
  };

  useEffect(() => { if (selected && !estate.mailboxes.some((m) => m.address === selected)) setSelected(null); }, [estate, selected]);

  const finished = cfg.next > cfg.weekends;
  const started = cfg.next > 1;
  const isSample = estate === sampleEstate;
  const worst = now?.weekends.reduce((a, b) => (b.lockedOut.length > a.lockedOut.length ? b : a));
  const steps = now?.splits.filter((s) => !s.stops && s.cost > 0).length ?? 0;
  const before = useMemo(() => (given && view === "planned" ? review(estate, cfg, given) : null), [estate, cfg, given, view]);
  const planName = view === "planned" ? "The regrouped plan" : isSample ? "The department plan" : "The plan in your file";

  return (
    <>
      <header>
        <span className="mark">Mailbox move wave desk</span>
        <span className="who">{isSample ? "Sample: an invented parts maker" : "Your export"}, {count(estate.mailboxes.filter((m) => m.kind === "User").length, "person", "people")}, {count(estate.mailboxes.filter((m) => m.kind !== "User").length, "other mailbox", "other mailboxes")}</span>
        <button className="plain" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {now && worst && (
          <section className="lead">
            <div>
              <p className="what">For whoever plans a mailbox move to Microsoft 365: put people and the shared mailboxes they work in on the same weekend.</p>
              <h1>
                {now.people.length ? <>{planName} locks <em>{count(now.people.length, "person", "people")}</em> out of a mailbox they work in{before && before.people.length > now.people.length ? `, not ${before.people.length}` : ""}.</>
                  : steps ? <>{planName} locks nobody out, but leaves <em className="amber">{count(steps, "pair")}</em> to fix by hand.</>
                  : <>{planName} keeps everyone together with the mailboxes they work in.</>}
              </h1>
              <p>
                {worst.lockedOut.length > 0 && <>Worst Monday: {day(mondayDate(firstFriday, worst.weekend))}, {count(worst.lockedOut.length, "person", "people")} locked out at once. </>}
                <b>{now.cost.toFixed(1)} access-days lost{before && before.cost > now.cost ? `, down from ${before.cost.toFixed(1)}` : ""}.</b> {cfg.path === "hybrid" ? `Access works across the two sides once it is fixed by hand. Each fix counts as ${STEP_COST} of a day.` : "One access-day is one person without one mailbox they use, for one working day."}
              </p>
            </div>
            <div className="go">
              {view === "file" && <button className="main" disabled={!!busy} onClick={() => (planned ? setView("planned") : replan(estate, cfg, given, null))}>{planned ? "Show the regrouped plan" : "Regroup by who uses what"}</button>}
              {view === "planned" && given && !started && <button className="second" onClick={() => { cancel(); setBusy(""); setView("file"); setNight(null); setSizes([]); setNote(""); }}>{isSample ? "Show the department plan" : "Show the plan in my file"}</button>}
            </div>
          </section>
        )}

        <Rules estate={estate} cfg={cfg} firstFriday={firstFriday} onFriday={setFirstFriday} onChange={change} started={started} finished={finished} />

        <div aria-live="polite" className="news now">
          {busy && <p className="busy">{busy}…</p>}
          {!busy && note && <p>{note} <button className="plain" onClick={() => setNote("")}>Hide</button></p>}
        </div>
        <div aria-live="polite" className="news">
          {conflicts.map((c) => (
            <p key={c.text} className="conflict">
              <b>No plan fits these rules.</b> {c.text} {now && "The map still shows the last plan. "}
              {c.fix && <button className="second" onClick={() => change(c.fix!.weekends ? { weekends: c.fix!.weekends } : { together: cfg.together.slice(0, -1) }, true)}>{c.fix.label}</button>}
            </p>
          ))}
          {!conflicts.length && now?.broken.map((b) => <p key={b} className="conflict">{b}</p>)}
        </div>

        {now && waves && (
          <>
            <WaveMap estate={estate} cfg={cfg} waves={waves} review={now} firstFriday={firstFriday} selected={selected} onSelect={setSelected} />
            <Legend path={cfg.path} />
            <label className="find">Show the lines of
              <select value={selected ?? ""} onChange={(e) => setSelected(e.target.value || null)}>
                <option value="">everyone</option>
                {[...estate.mailboxes].sort((a, b) => (a.name < b.name ? -1 : 1)).map((m) => <option key={m.address} value={m.address}>{m.name}</option>)}
              </select>
            </label>
            {selected && <Person estate={estate} waves={waves} address={selected} onClose={() => setSelected(null)} />}
          </>
        )}

        <nav aria-label="Details">
          {TABS.map((t) => (
            <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
              {t}{t === "Split access" && now ? ` (${now.splits.length})` : t === "Left out" ? ` (${estate.dropped.reduce((n, d) => n + d.count, 0)})` : ""}
            </button>
          ))}
        </nav>
        <section className="panel">
          {tab === "Split access" && now && waves && <Stops estate={estate} cfg={cfg} waves={waves} review={now} firstFriday={firstFriday} canKeep={view === "planned"} busy={!!busy || conflicts.length > 0} onKeep={(p) => change({ together: [...cfg.together, p] })} onDrop={(i) => change({ together: cfg.together.filter((_, k) => k !== i) })} />}
          {tab === "Move night" && now && waves && <Night key={cfg.next} estate={estate} cfg={cfg} waves={waves} finished={finished} blocked={conflicts.length > 0} result={night} busy={!!busy} onAsk={askNight} onClear={() => setNight(null)} onApply={applyNight} />}
          {tab === "Files for a weekend" && now && waves && <Files estate={estate} cfg={cfg} waves={waves} target={{ domain, firstFriday }} onDomain={setDomain} />}
          {tab === "Desk size" && now && <DeskSize cfg={cfg} regrouped={view === "planned"} rows={sizes} busy={!!busy} finished={finished || conflicts.length > 0} firstFriday={firstFriday} onAsk={askSizes} onUse={useSize} />}
          {tab === "Left out" && <LeftOut estate={estate} />}
          {tab === "Your own export" && <OwnExport onLoad={loadOwn} />}
        </section>
      </main>
      <footer>Everything is worked out in this browser tab. No export, name or plan is sent anywhere, and a reload starts from the sample again.</footer>
    </>
  );
}

function NumberField({ label, value, min, max, onChange, disabled }: { label: string; value: number; min: number; max: number; onChange: (n: number) => void; disabled?: boolean }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const bad = text.trim() === "" || !Number.isInteger(n) || n < min || n > max;
  const commit = () => { if (!bad && n !== value) onChange(n); };
  return (
    <label>
      {label}
      <input type="number" inputMode="numeric" min={min} max={max} value={text} disabled={disabled} aria-invalid={bad}
        onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />
      {bad && <span className="err">Whole number, {min} to {max}</span>}
    </label>
  );
}

function Rules({ estate, cfg, firstFriday, onFriday, onChange, started, finished }: { estate: Estate; cfg: Config; firstFriday: string; onFriday: (s: string) => void; onChange: (p: Partial<Config>) => void; started: boolean; finished: boolean }) {
  const departments = useMemo(() => [...new Set(estate.mailboxes.map((m) => m.department))].sort(), [estate]);
  const [dept, setDept] = useState(""), [weekend, setWeekend] = useState(1);
  const chosen = departments.includes(dept) ? dept : departments[0];
  const open = Array.from({ length: Math.max(0, cfg.weekends - cfg.next + 1) }, (_, i) => cfg.next + i);
  const wk = open.includes(weekend) ? weekend : (open[0] ?? 1);
  const exists = cfg.blackouts.some((b) => b.department === chosen && b.weekend === wk);
  return (
    <section className="rules" aria-label="Rules of this move">
      <label className="wide">
        Moving between
        <select value={cfg.path} disabled={started} onChange={(e) => onChange({ path: e.target.value as Path })}>
          {(Object.keys(PATHS) as Path[]).map((p) => <option key={p} value={p}>{PATHS[p].label}</option>)}
        </select>
      </label>
      <NumberField label="First weekend, people" value={cfg.pilot} min={1} max={3000} disabled={started} onChange={(pilot) => onChange({ pilot })} />
      <NumberField label="Later weekends, people" value={cfg.later} min={1} max={3000} disabled={finished} onChange={(later) => onChange({ later })} />
      <NumberField label="Weekends booked" value={cfg.weekends} min={Math.min(cfg.next, 52)} max={MAX_WEEKENDS} disabled={finished} onChange={(weekends) => onChange({ weekends })} />
      <label>
        First Friday
        <input type="date" value={firstFriday} disabled={started} onChange={(e) => /^\d{4}-/.test(e.target.value) && onFriday(e.target.value)} />
      </label>
      <div className="closed">
        <span className="cap">Closed weekends</span>
        {cfg.blackouts.map((b, i) => (
          <button key={`${b.department}${b.weekend}`} className="chip" disabled={finished} title="Open it again" onClick={() => onChange({ blackouts: cfg.blackouts.filter((_, k) => k !== i) })}>
            {b.department}, weekend {b.weekend} <span aria-label="remove">×</span>
          </button>
        ))}
        {!finished && (
          <span className="add">
            <select aria-label="Department" value={chosen} onChange={(e) => setDept(e.target.value)}>{departments.map((d) => <option key={d}>{d}</option>)}</select>
            <select aria-label="Weekend" value={wk} onChange={(e) => setWeekend(Number(e.target.value))}>{open.map((w) => <option key={w} value={w}>weekend {w}</option>)}</select>
            <button className="second" disabled={exists} onClick={() => onChange({ blackouts: [...cfg.blackouts, { department: chosen, weekend: wk }] })}>Close it</button>
          </span>
        )}
      </div>
    </section>
  );
}

function Legend({ path }: { path: Path }) {
  return (
    <p className="legend">
      <span><i className="k sq" /> mailbox of a team, room or service</span>
      <span><i className="k dot" /> person</span>
      {path === "separate" ? (
        <><span><i className="k dot hurt" /> person who loses access they use</span><span><i className="k stop" /> access that stops, thicker when used more</span><span><i className="k unused" /> stops, but unused for 90 days</span></>
      ) : <span><i className="k step" /> keeps working or needs one step by hand</span>}
    </p>
  );
}

function Person({ estate, waves, address, onClose }: { estate: Estate; waves: Waves; address: string; onClose: () => void }) {
  const me = estate.mailboxes.find((m) => m.address === address);
  if (!me) return null;
  const name = (a: string) => estate.mailboxes.find((m) => m.address === a)!.name;
  const links = estate.links.filter((l) => l.person === address || l.mailbox === address).sort((a, b) => (b.days ?? 0) - (a.days ?? 0));
  return (
    <aside className="person">
      <button className="plain" onClick={onClose}>Close</button>
      <b>{me.name}</b>, {me.department}, moves on weekend {waves[address]}.{" "}
      {links.length ? links.slice(0, 14).map((l) => {
        const other = l.person === address ? l.mailbox : l.person;
        const apart = waves[other] !== waves[address];
        return <span key={other + l.person} className={apart ? "tag bad" : "tag"}>{name(other)}{l.days === null ? "" : `, ${count(l.days, "day")} used`}{apart ? `, weekend ${waves[other]}` : ""}</span>;
      }) : "Shares no mailbox with anyone."}
      {links.length > 14 && <span className="tag">and {links.length - 14} more</span>}
    </aside>
  );
}
