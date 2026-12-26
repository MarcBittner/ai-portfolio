import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { ApiError } from "./api";
import Detail from "./Detail";
import OwnFile from "./OwnFile";
import { NumberField, Scale } from "./parts";
import type { Desk, Result, Settings, Start } from "./types";
import { adviceLabel, freshDesk, headline, hours, money, restore, startLabel, weeks } from "./view";

const KEY = "detection-sign-off";
const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");
const readStore = () => { try { return localStorage.getItem(KEY); } catch { return null; } };

export default function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [past, setPast] = useState<Desk[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [round, setRound] = useState(0);
  const [open, setOpen] = useState(location.hash.slice(1));
  const detail = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let live = true;
    api.start().then((s) => {
      if (!live) return;
      setStart(s);
      setDesk((d) => d ?? restore(readStore(), s));
      setError(null);
    }).catch((e) => live && setError(message(e)));
    return () => { live = false; };
  }, [round]);

  useEffect(() => {
    const go = () => setOpen(location.hash.slice(1));
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);

  useEffect(() => {
    if (!desk) return;
    try { localStorage.setItem(KEY, JSON.stringify(desk)); } catch { /* private window: the desk lives in this tab */ }
    const stop = new AbortController();
    const wait = setTimeout(() => {
      api.assess(desk, stop.signal).then((r) => { setResult(r); setError(null); })
        .catch((e) => { if (!stop.signal.aborted) setError(message(e)); });
    }, 150);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [desk, round]);

  const change = useCallback((next: (d: Desk) => Desk) => {
    setDesk((d) => {
      if (!d) return d;
      setPast((p) => [...p.slice(-19), d]);
      return next(d);
    });
  }, []);

  const shown = start?.rules.some((r) => r.id === open) ? open : "";
  const ready = !!result;
  useEffect(() => {
    if (shown && ready) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [shown, ready]);

  const trouble = error && (
    <div className="alert" role="alert">{error}{result && " The figures below do not include your latest changes."} <button onClick={() => setRound((n) => n + 1)}>Try again</button></div>
  );
  if (!start || !desk || !result) {
    return <main><h1>Poker detection sign-off</h1>{trouble || <p>Working out the week…</p>}
      {trouble && start && <button onClick={() => setDesk(freshDesk(start))}>Reset sample data</button>}</main>;
  }

  const set = (patch: Partial<Settings>) => change((d) => ({ ...d, settings: { ...d.settings, ...patch } }));
  const s = desk.settings;
  const over = result.now.hours > result.capacity;
  const full = Math.max(result.capacity, result.now.hours, result.plan.hours, 1);
  const first = result.rules.find((r) => r.advice.action === "fix" && r.best !== "shadow")
    ?? result.rules.find((r) => !["keep", "wait", "blocked"].includes(r.advice.action) && r.best !== "shadow");
  const firstRule = desk.rules.find((r) => r.id === first?.id);
  const unjudged = desk.rules.filter((r) => r.running && result.rules.find((x) => x.id === r.id)?.problem).length;

  const row = (id: string) => {
    const rule = desk.rules.find((r) => r.id === id)!, r = result.rules.find((x) => x.id === id)!;
    return (
      <li key={id} className={shown === id ? "rule on" : "rule"}>
        <a href={`#${id}`} onClick={() => { if (shown === id) detail.current?.scrollIntoView({ behavior: "smooth" }); }}>
          <span className="name"><b>{rule.name}</b><small>{rule.threat}</small>
            <small>{rule.running ? `Live: ${start.levels[rule.running.level]}` : `Asks to: ${start.levels[rule.asked]}`}</small></span>
          <span data-label="Closed cases">{r.proof ? <>{r.proof.right} cheating<br />
            <span className={r.proof.wrong ? "red" : ""}>{r.proof.wrong} innocent</span><br />
            <small>{r.proof.unchecked} never checked</small></> : "n/a"}</span>
          <span data-label="Proven right, at least">{r.proof ? <Scale floor={r.proof.floor} settings={s} /> : "n/a"}</span>
          <span data-label="Case hours a week">{hours(r.hours)}</span>
          <span data-label="Kept a week">{money(r.money)}</span>
          <span className="advice"><strong className={`tag ${r.advice.action}`}>{adviceLabel(r, start.levels)}</strong>
            <small>{r.advice.why}</small></span>
        </a>
      </li>
    );
  };
  const waiting = desk.rules.filter((r) => !r.running || result.rules.find((x) => x.id === r.id)?.changed);
  const live = desk.rules.filter((r) => !waiting.includes(r));

  return (
    <main>
      <header>
        <div>
          <h1>Poker detection sign-off</h1>
          <p>For the head of game security: which detection rules may act on players this week,
            and do your analysts have the hours?{!desk.csv && " All accounts here are invented."}</p>
        </div>
        <div className="tools">
          <button disabled={!past.length} onClick={() => { setDesk(past[past.length - 1]); setPast(past.slice(0, -1)); }}>
            Undo last change</button>
          <button onClick={() => { change(() => freshDesk(start)); history.replaceState(null, "", " "); setOpen(""); scrollTo(0, 0); }}>
            Reset sample data</button>
        </div>
      </header>
      {trouble}

      <section className="week">
        <div>
          <h2>Advice for this week</h2>
          <p className="headline">{headline(result, desk.rules)}</p>
          {first && firstRule && <p>{firstRule.name}: {first.advice.why}</p>}
          {firstRule && <a className="button" href={`#${firstRule.id}`}>{startLabel(firstRule.name)}</a>}
        </div>
        <div className="load">
          {([["Live now", result.now, over], ["With this advice", result.plan, false]] as const).map(([label, x, bad]) => (
            <div key={label} className="bar">
              <span>{label}</span>
              <span className="track"><i className={bad ? "low" : "high"} style={{ width: `${(100 * x.hours) / full}%` }} />
                <u style={{ left: `calc(${(100 * result.capacity) / full}% - 2px)` }} /></span>
              <span><b>{hours(x.hours)}</b> of {hours(result.capacity)} case hours, keeps <b>{money(x.money)}</b> a week</span>
            </div>
          ))}
          {over && <p className="red">The live rules need more hours than your team has. Cases will wait until you turn one off or add hours.</p>}
          {unjudged > 0 && <p className="red">{unjudged} live {unjudged === 1 ? "rule" : "rules"} cannot be judged on these accounts, so their hours are missing here.</p>}
        </div>
        <div className="team">
          <NumberField label="Analysts" value={s.analysts} max={200} whole onChange={(n) => set({ analysts: n })} />
          <NumberField label="Case hours each, a week" value={s.case_hours} max={60} onChange={(n) => set({ case_hours: n })} />
          <NumberField label="Hours until a case is opened" value={s.open_wait_h} max={720} onChange={(n) => set({ open_wait_h: n })} />
          <NumberField label="Bar to open a case" unit="%" value={s.review_bar} min={1} max={99} onChange={(n) => set({ review_bar: n })} />
          <NumberField label="Bar to freeze withdrawals" unit="%" value={s.hold_bar} min={1} max={99} onChange={(n) => set({ hold_bar: n })} />
        </div>
      </section>

      <section>
        <div className="cols" aria-hidden="true"><span>Rule</span><span>Closed cases</span><span>Proven right, at least</span>
          <span>Case hours a week</span><span>Kept a week</span><span>Advice</span></div>
        {waiting.length > 0 && <><h2>Waiting for your sign-off</h2><ul>{waiting.map((r) => row(r.id))}</ul></>}
        {live.length > 0 && <><h2>Live now</h2><ul>{live.map((r) => row(r.id))}</ul></>}
        <p className="foot">Judged on accounts from {weeks(result.records.judging)}, counted after appeals. “Kept” is money that confirmed cheats
          took and that was still on the site when the rule acted.
          {" "}{desk.csv && `Your file: ${desk.file}.`}</p>
      </section>

      <div ref={detail} className="anchor">
        {shown && <Detail key={shown} id={shown} desk={desk} start={start} result={result} change={change} />}
      </div>
      <OwnFile desk={desk} start={start} change={change} />
    </main>
  );
}
