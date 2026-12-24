import { useEffect, useMemo, useRef, useState } from "react";
import { analyse, type Analysis } from "./core/analyse";
import { flaggedSooner } from "./core/claims";
import { dayOf, longDate } from "./core/dates";
import type { ParsedLog, Problem } from "./core/log";
import { type Agreed, countFrom, type Edit, evaluate, makePlan, measuredAt } from "./core/plan";
import { LOG_END, sampleLog, SITES } from "./core/sample";
import type { Settings, Study } from "./core/types";
import { Fixes } from "./Fixes";
import { Losses } from "./Losses";
import { Note } from "./Note";
import { OwnLog } from "./OwnLog";
import { Say } from "./Say";
import { diagnosis, pct } from "./view";

export interface Account {
  id: string;
  name: string;
  studies: Study[];
  settings: Settings;
  edits: Record<string, Edit>;
  agreed: Agreed[];
  problems: Problem[];
  end: number;
}

const fresh = (): Account[] => SITES.map((s) => ({ id: s.id, name: s.name, studies: sampleLog(s.id), settings: { ...s.settings },
  edits: {}, agreed: [], problems: [], end: LOG_END }));

const TABS = ["Where use is lost", "What to fix first", "What you may say", "Note to the trust"] as const;
/** The sample generator can go on for a year; past that the invented site tells nothing new. */
const LAST_SAMPLE_DAY = LOG_END + 364;

export function App() {
  const [accounts, setAccounts] = useState(fresh);
  const [current, setCurrent] = useState(SITES[0].id);
  const [tab, setTab] = useState(0);
  const [adding, setAdding] = useState(false);
  const [round, setRound] = useState(0);
  const account = accounts.find((a) => a.id === current)!;
  const change = (patch: Partial<Account>) => setAccounts((list) => list.map((a) => (a.id === current ? { ...a, ...patch } : a)));

  const view = useMemo(() => {
    const { studies, settings, edits, agreed } = account;
    const last = studies.reduce((m, s) => Math.max(m, dayOf(s.acquired)), 0);
    const from = countFrom(agreed, last);
    const a = analyse(studies, settings, from);
    const plan = makePlan(a, settings, edits);
    const landed = agreed.filter((f) => f.lands <= last);
    return { a, plan, checks: evaluate(landed, studies, settings), pending: agreed.filter((f) => f.lands > last), sinceFix: from > -Infinity ? from : null,
      past: plan.verdict === "past" ? measuredAt(studies, settings) : null };
  }, [account.studies, account.settings, account.edits, account.agreed]);
  const { include, exclude, minAge } = account.settings;
  const sooner = useMemo(() => flaggedSooner(account.studies, account.settings), [account.studies, include, exclude, minAge]);

  const agree = () => {
    const now = view.plan.options.filter((o) => o.chosen).map(({ fix, lands }) => ({ fix, lands }));
    const ids = new Set(now.map((n) => n.fix.id));
    change({ agreed: [...account.agreed.filter((g) => !ids.has(g.fix.id)), ...now] });
  };
  const sample = SITES.some((s) => s.id === account.id);
  const later = () => {
    const end = account.end + 28;
    change({ end, studies: sampleLog(account.id, end, account.agreed), edits: {} });
    setTab(0);
  };
  const reset = () => { setAccounts(fresh()); setCurrent(SITES[0].id); setTab(0); setAdding(false); setRound((r) => r + 1); };
  const load = (log: ParsedLog, sameSite: boolean) => {
    const last = log.studies.reduce((m, s) => Math.max(m, dayOf(s.acquired)), 0);
    const old = accounts.find((a) => a.id === "own");
    const own: Account = sameSite && old ? { ...old, studies: log.studies, problems: log.problems, end: last, edits: {} }
      : { id: "own", name: "Your log", studies: log.studies, problems: log.problems, edits: {}, agreed: [], end: last,
        settings: { ...SITES[0].settings, target: 0.6, reviewDay: last + 61, freezeFrom: null, freezeTo: null } };
    setAccounts((list) => [...list.filter((a) => a.id !== "own"), own]);
    setCurrent("own"); setTab(0); setAdding(false);
  };

  return (
    <>
      <header className="top">
        <div><h1>Chest X-ray AI: usage review</h1><p>Before a contract review: is the AI really used, what is stopping it, what can you honestly say?</p></div>
        <button className="quiet onDark" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <nav className="sites" aria-label="Trust">
          {accounts.map((a) => (
            <button key={a.id} aria-pressed={!adding && a.id === current} onClick={() => { setCurrent(a.id); setAdding(false); setTab(0); }}>{a.name}</button>
          ))}
          <button aria-pressed={adding} onClick={() => setAdding(true)}>Use your own log</button>
        </nav>
        {adding ? <OwnLog hasOwn={accounts.some((a) => a.id === "own" && a.agreed.length > 0)} onLoad={load} /> : (
          <>
            <Headline account={account} a={view.a} lines={diagnosis(view.a, view.plan)} sinceFix={view.sinceFix} today={view.plan.today} />
            <div className="tabs" role="tablist">
              {TABS.map((t, i) => (
                <button key={t} role="tab" aria-selected={tab === i} onClick={() => setTab(i)}><b>{i + 1}</b> {t}</button>
              ))}
            </div>
            <section className="panel" role="tabpanel" key={`${account.id}-${round}`}>
              {tab === 0 && <Losses account={account} a={view.a} plan={view.plan} checks={view.checks} pending={view.pending} change={change} />}
              {tab === 1 && <Fixes account={account} a={view.a} plan={view.plan} past={view.past} change={change} onAgree={agree}
                onLater={sample && account.end < LAST_SAMPLE_DAY ? later : null} onNext={() => setTab(2)} />}
              {tab === 2 && <Say account={account} a={view.a} plan={view.plan} sooner={sooner} />}
              {tab === 3 && <Note a={view.a} plan={view.plan} settings={account.settings} sooner={sooner} />}
            </section>
          </>
        )}
        <p className="foot">All trusts, readers and studies are invented. A log you load stays in this browser tab. This is a usage review, not a medical device.</p>
      </main>
    </>
  );
}

function Headline({ account, a, lines, sinceFix, today }: { account: Account; a: Analysis; lines: string[]; sinceFix: number | null; today: number }) {
  const { settings: s } = account, left = s.reviewDay - today, ok = a.usedShare >= s.target;
  const first = useRef(true), box = useRef<HTMLElement>(null);
  useEffect(() => { if (first.current) first.current = false; else box.current?.scrollIntoView({ block: "nearest" }); }, [account.id, account.end]);
  return (
    <section className="head" ref={box}>
      <div className="figure">
        <span>Our dashboard says</span><strong>{pct(a.supplierShare)}</strong>
        <small>{a.returned} results returned of {a.received} studies the AI received</small>
      </div>
      <div className={`figure main ${ok ? "ok" : "low"}`}>
        <span>Readers really used</span><strong>{pct(a.usedShare)}</strong>
        <small>{a.used} opened before the report was signed, of {a.eligible} eligible studies</small>
      </div>
      <div className="figure">
        <span>The contract asks for</span><strong>{pct(s.target)}</strong>
        <small>Review {longDate(s.reviewDay)}{left > 0 ? `, ${left} days away` : ", already past"}</small>
      </div>
      <div className="why">
        <h2>Why the two numbers differ</h2>
        <ul>{lines.map((l) => <li key={l}>{l}</li>)}</ul>
        <small>Log {longDate(a.from)} to {longDate(a.to)}.{sinceFix !== null && a.from === sinceFix ? " Counted from the day the last agreed fix landed." : ""}</small>
      </div>
      {account.problems.length > 0 && <Problems account={account} />}
    </section>
  );
}

function Problems({ account }: { account: Account }) {
  const n = account.problems.length, share = n / (n + account.studies.length);
  return (
    <details className={`why ${share > 0.05 ? "warn" : ""}`}>
      <summary>{n} {n === 1 ? "row" : "rows"} set aside ({pct(share)}){share > 0.05 ? ". That is too many: fix the export before you quote any figure" : ""}</summary>
      <ul>{account.problems.slice(0, 20).map((p) => <li key={`${p.line}${p.why}`}>Line {p.line}: {p.why}</li>)}</ul>
      {n > 20 && <small>The first 20 of {n} are shown.</small>}
    </details>
  );
}
