import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Cases } from "./Cases";
import { Data } from "./Data";
import { LetterTab } from "./LetterTab";
import { Plan } from "./Plan";
import { Replies } from "./Replies";
import type { Claim, Reply, Review, Sample, State } from "./types";
import { day, keepSettled, money, monthName } from "./view";

const KEY = "managed-soc-sla-audit";
const TABS = ["Disputed cases", "Provider's reply", "Next month's split", "Letter", "Your data"] as const;
type Tab = (typeof TABS)[number];
const PLACES = ["cases", "reply", "split", "letter", "data"];

/** The tab and the case live in the address, so Back, reload and a copied link lead to the same place. */
function here(): { tab: Tab; picked: string | null } {
  const [place, id] = location.hash.slice(1).split("/");
  let picked: string | null = null;
  try {
    picked = id ? decodeURIComponent(id) : null;
  } catch { /* a damaged link opens the first case */ }
  return { tab: TABS[Math.max(0, PLACES.indexOf(place))], picked };
}
const go = (tab: Tab, id?: string) => {
  location.hash = PLACES[TABS.indexOf(tab)] + (id ? `/${encodeURIComponent(id)}` : "");
};

const fresh = (s: Sample): State => ({
  contract: s.contract, cases: s.cases, events: s.events, reply: s.reply, clauses: {}, settings: s.settings, found: null,
});

function saved(): State | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s.contract === "string" && typeof s.events === "string" && s.settings ? s : null;
  } catch {
    return null;
  }
}

/** What the audit is asked to judge. A claim we could not find in our own record is not sent. */
export const month = (s: State) => ({
  contract: s.contract, cases: s.cases, events: s.events, clauses: s.clauses, settings: s.settings,
  evidence: (s.found?.rows ?? []).filter((r) => r.proof !== "refused")
    .map(({ case: id, time, by, event, detail, reference, proof }: Claim) =>
      ({ case: id, time, by, event, detail, reference, proof })),
});

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState("");
  const [{ tab, picked }, setPlace] = useState(here);
  const latest = useRef(0);

  const load = useCallback(() => {
    setError("");
    call<Sample>("/api/sample").then((s) => {
      setSample(s);
      setState((now) => now ?? saved() ?? fresh(s));
    }).catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    const moved = () => setPlace(here());
    addEventListener("hashchange", moved);
    return () => removeEventListener("hashchange", moved);
  }, []);

  const run = useCallback(async (s: State) => {
    const mine = ++latest.current;
    try {
      const r = await call<Review>("/api/review", month(s));
      if (mine === latest.current) {
        setReview(r);
        setError("");
      }
      return "";
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
      return (e as Error).message;
    }
  }, []);

  useEffect(() => {
    if (!state) return;
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch { /* private windows may refuse; the audit still works */ }
    const t = setTimeout(() => run(state), 150);
    return () => clearTimeout(t);
  }, [state, run]);

  const change = (part: Partial<State>) => setState((s) => s && { ...s, ...part });
  const reset = () => {
    if (!sample) return;
    setState(fresh(sample));
    go("Disputed cases");
  };
  const keep = (reply: Reply, asked: State) => setState((s) =>
    s && s.reply === asked.reply && s.cases === asked.cases && s.events === asked.events
      ? { ...s, found: keepSettled(reply, s.found) } : s);

  if (!sample || !state || !review) {
    return (
      <main className="wait">
        {error ? <><p role="alert">{error}</p>
          <button onClick={() => (state ? run(state) : load())}>Try again</button>{" "}
          {sample && <button className="quiet" onClick={reset}>Reset sample data</button>}</>
          : <p>Loading the month...</p>}
      </main>
    );
  }
  const t = review.totals;
  const altered = Object.entries(review.reading).some(([k, v]) => v !== review.contract_reading[k]);
  const open = (id: string) => go("Disputed cases", id);
  return (
    <>
      <header>
        <div>
          <strong>Managed SOC SLA audit</strong>
          <span>{review.service}, service report for {monthName(review.month)}. Invented data unless you load your own.</span>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <section className="verdict" aria-live="polite">
          <div><h1>
            Your provider reports <b>{t.reported_percent}%</b> of cases in time.
            By {altered ? "your changed reading" : "the contract clock"} it is <b className="ours">{t.contract_percent}%</b>.
          </h1>
          <p>For the manager who holds an outside SOC to its contract. Start with the disputed cases, then
            check what the provider says back.</p>
          {tab === "Disputed cases" &&
            <button onClick={() => { go("Provider's reply"); setTimeout(() => document.querySelector("nav")?.scrollIntoView({ block: "nearest" }), 50); }}>Check the provider's reply</button>}</div>
          <dl>
            <div><dt>To contest</dt><dd>{t.contest}<small> of {t.cases} cases</small></dd></div>
            <div><dt>Credit to claim</dt><dd>{money(t.credit, t.currency)}<small> by {day(t.claim_by)}</small></dd></div>
            <div><dt>In their favour</dt><dd>{t.in_their_favour}<small> reported missed, was met</small></dd></div>
            <div><dt>Not provable</dt><dd>{t.cannot_prove}<small> left as reported</small></dd></div>
          </dl>
        </section>
        {altered && <p className="note">You changed how the contract is read. These figures, and a letter written now, do not follow the
          contract as loaded.{" "}<button className="quiet" onClick={() => change({ clauses: {} })}>Use the contract's own terms</button></p>}
        {error && <p className="error" role="alert">{error} The figures below are from the last audit that worked.{" "}
          <button className="quiet" onClick={() => run(state)}>Try again</button></p>}
        <nav aria-label="Sections">
          {TABS.map((name) => (
            <button key={name} aria-current={tab === name ? "page" : undefined} onClick={() => go(name)}>
              {name}{name === "Provider's reply" && state.found &&
                ` (${state.found.rows.filter((r) => r.proof === "claimed").length} open)`}
            </button>
          ))}
        </nav>
        {tab === "Disputed cases" && (
          <Cases review={review} picked={picked} pick={open}
            read={(k, v) => change({ clauses: { ...state.clauses, [k]: v } })} />)}
        {tab === "Provider's reply" && <Replies state={state} review={review} change={change} keep={keep} open={open} />}
        {tab === "Next month's split" && (
          <Plan review={review} settings={state.settings} set={(settings) => change({ settings })} />)}
        {tab === "Letter" && <LetterTab key={JSON.stringify([state.contract, state.cases, state.events, state.clauses, state.found])}
          state={state} review={review} model={sample.model} />}
        {tab === "Your data" && (
          <Data state={state} sample={sample} use={async (files) => {
            const next: State = { ...state, ...files, clauses: {}, found: null, reply: files.cases === sample.cases ? sample.reply : "" };
            const problem = await run(next);
            if (!problem) { setState(next); go("Disputed cases"); }
            else setError("");
            return problem;
          }} />)}
      </main>
    </>
  );
}
