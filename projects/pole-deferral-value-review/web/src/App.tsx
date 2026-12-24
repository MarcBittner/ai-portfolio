import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, get, send, setReview } from "./api";
import { AssumptionsPanel } from "./Assumptions";
import { Import } from "./Import";
import { LedgerList, MeasureList, OpenOrders, Unmatched } from "./Lists";
import { PoleView } from "./PoleView";
import { Review } from "./Review";
import { Tour } from "./Tour";
import type { MatchCounts, Summary } from "./types";
import { count, many, money, signed } from "./view";

export interface Shared {
  summary: Summary;
  version: number;
  go: (tab: string) => void;
  act: <T>(work: () => Promise<T>, say?: (result: T) => string) => Promise<T | undefined>;
}

interface Stages { read?: Summary["read"]; match?: MatchCounts; check?: { poles_checked: number; seconds: number }; busy: boolean }

type Tab = [key: string, label: string, n: (s: Summary) => number | null];
const TABS: Tab[] = [
  ["unmatched", "Not matched", (s) => s.match.not_matched + s.match.plan_not_in_poles],
  ["measure", "Measure first", (s) => s.visits.visits],
  ["still_open", "Proven, but order still open", (s) => s.still_open.poles],
  ["review", "Value review", () => null],
  ["assumptions", "Assumptions", () => null],
];

function moved(a: Summary, b: Summary): string {
  const parts = b.steps.flatMap((s, i) => {
    const was = a.steps[i];
    if (was.poles === s.poles && was.dollars === s.dollars) return [];
    const n = s.poles - was.poles;
    return [`${s.label}: ${n > 0 ? "+" : ""}${many(n, "pole")}, ${signed(s.dollars - was.dollars)}`];
  });
  return parts.length ? parts.join(". ") + "." : "";
}

const hash = () => decodeURIComponent(location.hash.slice(1));

export function App() {
  const [summary, setSummary] = useState<Summary>();
  const [version, setVersion] = useState(0);
  const [tab, setTab] = useState(hash);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [stages, setStages] = useState<Stages>();
  const [tour, setTour] = useState(false);
  const last = useRef<Summary>();
  const running = useRef(false);
  const panel = useRef<HTMLElement>(null);

  const refresh = useCallback(async () => {
    const next = await get<Summary>("/api/summary");
    const change = last.current && last.current.sample === next.sample ? moved(last.current, next) : "";
    last.current = next;
    setSummary(next);
    setVersion((v) => v + 1);
    return change;
  }, []);

  const go = useCallback((next: string) => {
    if (hash() !== next) location.hash = next;
    setTab(next);
    setError("");
    setNote("");
    setTimeout(() => panel.current?.scrollIntoView({ block: "start" }), 60);
  }, []);

  const failed = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.problem.kind === "expired") {
      setReview(null);
      last.current = undefined;
      refresh().catch(() => undefined);
    }
    setError(e instanceof Error ? e.message : String(e));
  }, [refresh]);

  const act = useCallback<Shared["act"]>(async (work, say) => {
    if (running.current) return undefined;
    running.current = true;
    setError("");
    setNote("Working…");
    try {
      const result = await work();
      const change = await refresh();
      setNote([say?.(result), change].filter(Boolean).join(" "));
      return result;
    } catch (e) {
      setNote("");
      failed(e);
      return undefined;
    } finally {
      running.current = false;
    }
  }, [refresh, failed]);

  useEffect(() => {
    refresh().catch(failed);
    const follow = () => setTab(hash());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, [refresh, failed]);

  const start = useCallback(() => act(async () => {
    setStages({ busy: true });
    try {
      const read = await send<Summary["read"]>("/api/run/read");
      setStages({ read, busy: true });
      const match = await send<MatchCounts>("/api/run/match");
      setStages({ read, match, busy: true });
      const check = await send<Stages["check"]>("/api/run/check");
      setStages({ read, match, check, busy: false });
    } catch (e) {
      setStages(undefined);
      throw e;
    }
  }), [act]);

  const reset = () => act(async () => {
    await send("/api/import", undefined, "DELETE");
    setReview(null);
    setStages(undefined);
    last.current = undefined;
  }, () => "The sample is back to how it started.");

  const leaveOwn = () => act(async () => {
    await send("/api/import", undefined, "DELETE");
    setReview(null);
    setStages(undefined);
    last.current = undefined;
    go("");
  }, () => "Your files are gone from memory. This is the sample again.");

  if (!summary) return <main>{error ? <p role="alert">{error}</p> : <p>Loading the review…</p>}</main>;

  const shared: Shared = { summary, version, go, act };
  const most = Math.max(1, ...summary.steps.map((s) => s.dollars));
  const step = summary.steps.find((s) => s.key === tab);
  const pole = tab.startsWith("pole/") ? tab.slice(5) : "";
  const known = !!pole || !!step || ["files", "on_paper", "spent_anyway", ...TABS.map(([key]) => key)].includes(tab);
  const poles = (key: string) => summary.steps.find((s) => s.key === key)!.poles;

  return (
    <main className={tour ? "with-tour" : ""}>
      <header>
        <h1>Which pole replacements can you stop, and can you prove it?</h1>
        <p className="lead">The utility planned to replace <b>{count(poles("planned"))}</b> wood poles. On measured values, <b>{count(poles("proven"))}</b> of them pass the strength check and can stay. The replacement order was really stopped for <b>{count(poles("used"))}</b>.</p>
        <p className="quiet small">
          {summary.sample
            ? "The utility, its poles and its costs are invented. Your changes stay in this tab."
            : "You are looking at your own files. They are held in memory only and forgotten after an hour without use, or earlier when many people are here."}
          {" "}Screening check, not a design.
        </p>
        <div className="row">
          <button onClick={start} disabled={stages?.busy}>Start the quarterly review</button>
          <button className="second" onClick={() => go("files")}>Use your own files</button>
          {summary.sample
            ? <>
                <button className="link" onClick={() => setTour(true)}>3-minute tour</button>
                <button className="link" onClick={reset}>Reset sample data</button>
              </>
            : <button className="link" onClick={leaveOwn}>Back to the sample</button>}
        </div>
      </header>

      {stages && (
        <ol className="stages" aria-live="polite">
          <li>{stages.read ? <>Read <b>{count(stages.read.poles)}</b> poles, <b>{count(stages.read.plan)}</b> planned replacements and <b>{count(stages.read.orders)}</b> work orders.</> : "Reading the three files…"}</li>
          {stages.read && <li>{stages.match ? <>Orders: <b>{count(stages.match.id)}</b> matched by id, <b>{count(stages.match.position)}</b> by position{stages.match.hand > 0 && <>, <b>{stages.match.hand}</b> by hand</>}, <b>{stages.match.not_matched}</b> not matched.{stages.match.plan_not_in_poles > 0 && <> <b>{stages.match.plan_not_in_poles}</b> planned poles are not in the pole list.</>} <button className="link" onClick={() => go("unmatched")}>Open Not matched</button></> : "Joining the files…"}</li>}
          {stages.match && <li>{stages.check ? <>Checked <b>{count(stages.check.poles_checked)}</b> poles in <b>{stages.check.seconds.toFixed(2)}</b> seconds.</> : "Checking every pole…"}</li>}
        </ol>
      )}

      <section aria-label="Steps from plan to booked value">
        <div className="bars">
          {summary.steps.map((s) => (
            <button key={s.key} className={`bar ${tab === s.key ? "on" : ""}`} onClick={() => go(s.key)}
              title={`Open the ${count(s.poles)} poles behind “${s.label}”`}>
              <span className="bar-label">{s.label}</span>
              <span className="bar-track"><i className={s.key} style={{ width: `${(s.dollars / most) * 100}%` }} /></span>
              <span className="bar-n"><b>{count(s.poles)}</b> {s.poles === 1 ? "pole" : "poles"}</span>
              <span className="bar-n">{money(s.dollars)}</span>
            </button>
          ))}
        </div>
        <p className="quiet small">Dollars here are planned replacement cost. What it is worth to defer them is in the value review.
          {summary.on_paper.poles > 0 && <> Another <button className="link" onClick={() => go("on_paper")}>{many(summary.on_paper.poles, "pole")}</button> pass on assumed values only and count for nothing yet.</>}
        </p>
        <p className="finding">{summary.sentence}</p>
      </section>

      {(error || note) && (
        <div className="result" role={error ? "alert" : "status"}>
          <span>{error || note}</span>
          <button className="link" onClick={() => { setError(""); setNote(""); }}>Close</button>
        </div>
      )}

      <nav aria-label="Lists">
        {TABS.map(([key, label, n]) => (
          <button key={key} className={tab === key ? "on" : ""} aria-current={tab === key} onClick={() => go(key)}>
            {label}{n(summary) !== null && <span> {count(n(summary)!)}</span>}
          </button>
        ))}
      </nav>

      <section className={known ? "panel open" : "panel"} ref={panel}>
        {tab === "unmatched" && <Unmatched {...shared} />}
        {tab === "measure" && <MeasureList {...shared} />}
        {tab === "still_open" && <OpenOrders {...shared} />}
        {tab === "review" && <Review {...shared} />}
        {tab === "assumptions" && <AssumptionsPanel {...shared} />}
        {tab === "files" && <Import {...shared} loaded={() => { last.current = undefined; setStages(undefined); }} />}
        {pole && <PoleView key={pole} id={pole} {...shared} />}
        {step && step.key !== "measure" && <LedgerList name={step.key} title={step.label} {...shared} />}
        {tab === "on_paper" && <LedgerList name="on_paper" title="Pass on assumed values only" {...shared} />}
        {tab === "spent_anyway" && <LedgerList name="spent_anyway" title="Replaced although proven good" {...shared} />}
        {!known && <p className="quiet">Open a bar or a list above to see the poles behind the number.</p>}
      </section>

      {tour && <Tour go={go} start={start} close={() => setTour(false)} />}
    </main>
  );
}
