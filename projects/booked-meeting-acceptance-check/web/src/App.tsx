import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Call, type Rule, type Week } from "./api";
import { CallForm } from "./CallForm";
import { Detail } from "./Detail";
import { crmCsv, headline, load, save, VERDICT } from "./logic";
import { RulePanel } from "./RulePanel";

const say = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Try again.");

export function App() {
  const [calls, setCalls] = useState<Call[]>([]);
  const [rule, setRule] = useState<Rule | null>(null);
  const [selected, setSelected] = useState("");
  const [week, setWeek] = useState<Week | null>(null);
  const [undo, setUndo] = useState<Call | null>(null);
  const [panel, setPanel] = useState<"" | "rule" | "form">("");
  const [editing, setEditing] = useState<Call | null>(null);
  const [error, setError] = useState("");
  const turn = useRef(0);
  const detail = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLElement>(null);

  /** Checks first and keeps the change only when the server could read it. The newest request wins. */
  const apply = useCallback(async (next: Call[], r: Rule, pick: string) => {
    const mine = ++turn.current;
    try {
      const w = await api.week(next, r);
      if (mine !== turn.current) return false;
      setCalls(next); setRule(r); setWeek(w); setSelected(pick); setError("");
      save(localStorage, { calls: next, rule: r, selected: pick });
      return true;
    } catch (e) {
      if (mine === turn.current) setError(say(e));
      return false;
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const s = await api.sample();
      setUndo(null); setPanel(""); setEditing(null);
      await apply(s.calls, s.rule, s.calls[0].id);
    } catch (e) { setError(say(e)); }
  }, [apply]);

  useEffect(() => {
    const kept = load(localStorage);
    void (async () => { if (!kept || !(await apply(kept.calls, kept.rule, kept.selected))) await reset(); })();
  }, [apply, reset]);

  // The browser's Back button returns to the meeting that was open before.
  useEffect(() => {
    const back = (e: PopStateEvent) => {
      setUndo(null);
      if (e.state?.id) setSelected(e.state.id);
      if (narrow()) list.current?.scrollIntoView();
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  if (!week || !rule) {
    return <main className="page"><p className="loading" role="status">{error || "Reading this week's calls..."}</p>
      {error && <button className="primary" onClick={reset}>Try again</button>}</main>;
  }

  const at = Math.max(0, week.reviews.findIndex((r) => r.id === selected));
  const review = week.reviews[at];
  const call = calls[at];
  // Waits until a closed form is gone, or the page would stop at the wrong place.
  const showDetail = () => setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth" }), 60);
  const change = async (c: Call) => {
    const before = call;
    const ok = await apply(calls.map((x) => (x.id === c.id ? c : x)), rule, c.id);
    if (ok) { setUndo(before); if (narrow()) showDetail(); }
    return ok;
  };
  const open = (id: string) => {
    history.replaceState({ id: review.id }, "");
    history.pushState({ id }, "");
    setSelected(id); setUndo(null);
    save(localStorage, { calls, rule, selected: id });
    if (narrow()) showDetail();
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([crmCsv(week.reviews)], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "crm-update.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <main className="page">
      <header className="top">
        <div>
          <h1>Will the account executive keep this meeting?</h1>
          <p>For BDRs and their managers. This reads the call behind each booked meeting and checks that the <b>buyer</b>,
            not the rep, gave the answers your account executives (AEs) ask for. Pick a meeting to see what is missing and what to ask on the call-back.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <section className="week" aria-label="This week">
        <h2>{headline(week)}</h2>
        <ol className="slots" aria-hidden="true">
          {[...week.reviews].sort((a, b) => rank(a.verdict) - rank(b.verdict)).map((r) => <li key={r.id} className={r.verdict} />)}
        </ol>
        <div className="tools">
          <button className="primary" aria-expanded={panel === "form"} onClick={() => { setEditing(null); setPanel(panel === "form" ? "" : "form"); }}>Check my own call</button>
          <button aria-expanded={panel === "rule"} onClick={() => setPanel(panel === "rule" ? "" : "rule")}>Change what AEs accept</button>
          <button onClick={download}>Download CRM update</button>
        </div>
      </section>

      {error && <p className="error toast" role="alert">{error} <button className="link" onClick={() => setError("")}>Close</button></p>}
      {panel === "rule" && <RulePanel rule={rule} onChange={(r) => apply(calls, r, review.id)} onClose={() => setPanel("")} />}
      {panel === "form" && <CallForm key={editing?.id ?? "new"} rule={rule} start={editing} onClose={() => setPanel("")}
        onDone={async (c) => {
          const known = calls.some((x) => x.id === c.id);
          const ok = await apply(known ? calls.map((x) => (x.id === c.id ? c : x)) : [c, ...calls], rule, c.id);
          if (ok) { setPanel(""); setUndo(null); showDetail(); }
          return ok;
        }} />}

      <div className="desk">
        <nav ref={list} aria-label="Booked meetings">
          <h3>Booked meetings</h3>
          <ul className="ledger">
            {week.reviews.map((r, i) => (
              <li key={r.id}>
                <button className="row" aria-current={i === at} onClick={() => open(r.id)}>
                  <span className="when">{calls[i].meeting || "No time"}</span>
                  <span className="who"><b>{calls[i].company}</b><small>{r.reason}</small></span>
                  <span className={`tag ${r.verdict}`}>{VERDICT[r.verdict]}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div ref={detail} className="detail">
          <Detail key={review.id} call={call} review={review} rule={rule} undo={undo?.id === call.id ? undo : null}
            onList={() => list.current?.scrollIntoView({ behavior: "smooth" })} onChange={change} onUndo={async () => { if (undo && (await apply(calls.map((x) => (x.id === undo.id ? undo : x)), rule, undo.id))) setUndo(null); }}
            onEdit={() => { setEditing(call); setPanel("form"); window.scrollTo({ top: 0, behavior: "smooth" }); }}
            onRemove={call.id.startsWith("own-") && calls.length > 1 ? () => {
              const rest = calls.filter((x) => x.id !== call.id);
              void apply(rest, rule, rest[0].id);
            } : undefined} />
        </div>
      </div>
      <footer>Sample week of 11 January 2027. All companies, people and calls are invented. Calls you add stay in this browser.
        The server reads them to answer and keeps nothing.
        "Read again with AI" also sends that one call to a language model, if one is connected.</footer>
    </main>
  );
}

const narrow = () => window.matchMedia("(max-width: 900px)").matches;
const rank = (v: string) => ["ready", "callback", "later", "release", "stop"].indexOf(v);
