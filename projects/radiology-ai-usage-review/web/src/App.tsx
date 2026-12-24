import { useEffect, useMemo, useRef, useState } from "react";
import { analyse, type Analysis } from "./core/analyse";
import { flaggedSooner } from "./core/claims";
import { dayOf, longDate } from "./core/dates";
import type { ParsedLog, Problem } from "./core/log";
import { agree, type Agreed, carry, countFrom, type Edit, evaluate, makePlan, measuredAt, type Plan } from "./core/plan";
import { LOG_END, sampleLog, SITES } from "./core/sample";
import type { Settings, Study } from "./core/types";
import { Fixes } from "./Fixes";
import { Losses } from "./Losses";
import { Note } from "./Note";
import { OwnLog } from "./OwnLog";
import { Say } from "./Say";
import { diagnosis, nextStep, pct } from "./view";

export interface Account {
  id: string;
  name: string;
  short: string;
  studies: Study[];
  settings: Settings;
  edits: Record<string, Edit>;
  agreed: Agreed[];
  problems: Problem[];
  end: number;
  /** The agreed use and review date are placeholders until the reader sets one of them. */
  assumed: boolean;
  /** What the reader wrote in the note, kept while the figures it was checked against are the same. */
  draft: { facts: string; text: string; source: string; reason: string } | null;
}

const fresh = (): Account[] => SITES.map((s) => ({ id: s.id, name: s.name, short: s.short, studies: sampleLog(s.id), settings: { ...s.settings },
  edits: {}, agreed: [], problems: [], end: LOG_END, assumed: false, draft: null }));

const TABS = ["Where use is lost", "What to fix first", "What you may say", "Note to the trust"] as const;
/** The sample generator can go on for a year; past that the invented site tells nothing new. */
const LAST_SAMPLE_DAY = LOG_END + 364;

/** The address keeps the trust and the tab, so the Back button and a reload return to the same screen. */
function place() {
  const [id, tab] = window.location.hash.slice(1).split("/");
  return { id: [...SITES.map((s) => s.id), "own", "load"].includes(id) ? id : SITES[0].id, tab: Math.min(3, Math.max(0, (Number(tab) || 1) - 1)) };
}

export function App() {
  const [accounts, setAccounts] = useState(fresh);
  const [where, setWhere] = useState(place);
  const [round, setRound] = useState(0);
  const { tab } = where, adding = where.id === "load" || (where.id === "own" && !accounts.some((a) => a.id === "own"));
  const account = accounts.find((a) => a.id === where.id) ?? accounts[0];
  const change = (patch: Partial<Account>) => setAccounts((list) => list.map((a) => (a.id === account.id ? { ...a, ...patch } : a)));
  const go = (id: string, tab = 0) => {
    const hash = `#${id}/${tab + 1}`;
    if (window.location.hash !== hash) window.history.pushState(null, "", hash);
    setWhere({ id, tab });
  };
  // The panel can be below the edge of a phone screen, where a changed tab would look like a dead button.
  const tabs = useRef<HTMLDivElement>(null);
  const goTo = (tab: number) => { go(account.id, tab); tabs.current?.scrollIntoView({ block: "start" }); };
  useEffect(() => {
    const back = () => setWhere(place());
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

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

  const sample = SITES.some((s) => s.id === account.id);
  const later = () => {
    const end = account.end + 28;
    change({ end, studies: sampleLog(account.id, end, account.agreed), edits: carry(account.agreed, end) });
    go(account.id);
  };
  const reset = () => { setAccounts(fresh()); go(SITES[0].id); setRound((r) => r + 1); };
  const load = (log: ParsedLog, sameSite: boolean) => {
    const last = log.studies.reduce((m, s) => Math.max(m, dayOf(s.acquired)), 0);
    const old = accounts.find((a) => a.id === "own");
    const own: Account = sameSite && old ? { ...old, studies: log.studies, problems: log.problems, end: last, edits: carry(old.agreed, last) }
      : { id: "own", name: "Your log", short: "Your log", assumed: true, draft: null, studies: log.studies, problems: log.problems, edits: {}, agreed: [], end: last,
        settings: { ...SITES[0].settings, target: 0.6, reviewDay: last + 61, freezeFrom: null, freezeTo: null } };
    setAccounts((list) => [...list.filter((a) => a.id !== "own"), own]);
    go("own"); setRound((r) => r + 1);
  };

  return (
    <>
      <header className="top">
        <div><h1>Chest X-ray AI: usage review</h1><p>For the supplier's application specialist, before a contract review: is the AI really used, what stops it, what can you honestly say?</p></div>
        <button className="quiet onDark" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <nav className="sites" aria-label="Trust">
          {accounts.map((a) => (
            <button key={a.id} aria-pressed={!adding && a.id === account.id} onClick={() => go(a.id)}>{a.short}<span className="rest">{a.name.slice(a.short.length)}</span></button>
          ))}
          <button aria-pressed={adding} onClick={() => go("load")}>Use your own log</button>
        </nav>
        {adding ? <OwnLog hasOwn={accounts.some((a) => a.id === "own" && a.agreed.length > 0)} onLoad={load} /> : (
          <>
            <Headline account={account} a={view.a} lines={diagnosis(view.a, view.plan)} sinceFix={view.sinceFix} plan={view.plan} onNext={() => goTo(1)} />
            <div className="tabs" role="tablist" ref={tabs}>
              {TABS.map((t, i) => (
                <button key={t} role="tab" aria-selected={tab === i} onClick={() => go(account.id, i)}><b>{i + 1}</b> {t}</button>
              ))}
            </div>
            <section className="panel" role="tabpanel" key={`${account.id}-${round}`}>
              {tab === 0 && <Losses account={account} a={view.a} plan={view.plan} checks={view.checks} pending={view.pending} change={change} />}
              {tab === 1 && <Fixes account={account} a={view.a} plan={view.plan} past={view.past} change={change} onAgree={() => change({ agreed: agree(account.agreed, view.plan, view.a.to) })}
                onLater={sample && account.end < LAST_SAMPLE_DAY ? later : null} onNext={() => goTo(2)} />}
              {tab === 2 && <Say account={account} a={view.a} plan={view.plan} sooner={sooner} />}
              {tab === 3 && <Note a={view.a} plan={view.plan} settings={account.settings} sooner={sooner} draft={account.draft} onDraft={(draft) => change({ draft })} />}
            </section>
          </>
        )}
        <p className="foot">All trusts, readers and studies are invented. A log you load stays in this browser tab. This is a usage review, not a medical device.</p>
      </main>
    </>
  );
}

function Headline({ account, a, lines, sinceFix, plan, onNext }: { account: Account; a: Analysis; lines: string[]; sinceFix: number | null; plan: Plan; onNext: () => void }) {
  const { settings: s } = account, left = s.reviewDay - plan.today, ok = a.usedShare >= s.target;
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
        <small>Review {longDate(s.reviewDay)}{left > 0 ? `, ${left} ${left === 1 ? "day" : "days"} after this log` : ", already past"}</small>
        {account.assumed && <small className="warn">Placeholders. Set your own under "What to fix first".</small>}
      </div>
      <div className="why">
        <h2>What holds use back</h2>
        <ul>{lines.map((l) => <li key={l}>{l}</li>)}</ul>
        <small>Counted over the last {a.to - a.from + 1} days of the log, {longDate(a.from)} to {longDate(a.to)}.{sinceFix !== null && a.from === sinceFix ? " That starts on the day the last agreed fix landed." : ""}</small>
        <p className="next"><button onClick={onNext}>See what to fix first</button> <b>{nextStep(plan, s)}</b></p>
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
