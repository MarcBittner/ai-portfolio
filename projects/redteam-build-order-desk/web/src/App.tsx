import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Grader } from "./Grader";
import { Order } from "./Order";
import { MondayNote, OwnPlan } from "./Papers";
import { People } from "./People";
import { Reports } from "./Reports";
import type { Engagement, Evidence, Mode, Plan, Result } from "./types";
import { adviceChange, tightest, withoutUnknown } from "./view";
import { Waiting } from "./Waiting";

interface Desk { plan: Plan; asked: string[]; mine: string[]; mode: Mode }
interface Sample { plan: Plan; order: string[]; csv: string }
const KEEP = "build-order-desk";

function stored(): Desk | null {
  try { return JSON.parse(sessionStorage.getItem(KEEP) ?? "null"); } catch { return null; }
}

export default function App() {
  const [desk, setDesk] = useState<Desk | null>(stored);
  const [sample, setSample] = useState<Sample | null>(null);
  const [r, setR] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [changed, setChanged] = useState("");
  const lastBest = useRef<Result | null>(null);
  const turn = useRef(0);

  const fresh = (s: Sample): Desk => ({ plan: s.plan, asked: s.order, mine: s.order, mode: "asked" });
  const load = useCallback(async () => {
    setError("");
    try { const s = await call<Sample>("sample"); setSample(s); setDesk((d) => d ?? fresh(s)); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const solve = useCallback(async (d: Desk) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const order = d.mode === "best" ? null : d.mode === "asked" ? d.asked : d.mine;
      const next = await call<Result>("plan", { plan: d.plan, order, compare: d.mode === "asked" ? null : d.asked });
      if (mine !== turn.current) return;
      if (next.best) {
        setChanged(lastBest.current ? adviceChange(lastBest.current, next) : "");
        lastBest.current = next;
      } else setChanged("");
      setR(next); setError("");
      // Only a plan the server accepted is kept, so a reload cannot bring back a refused one.
      try { sessionStorage.setItem(KEEP, JSON.stringify(d)); } catch { /* a private window may refuse; the plan then lives until reload */ }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (!desk) return;
    const t = setTimeout(() => void solve(desk), r ? 350 : 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [desk, solve]);

  if (!desk || !r) return <main>{error ? <p role="alert">{error} <button onClick={() => (desk ? void solve(desk) : void load())}>Try again</button> {sample && <button className="quiet" onClick={() => setDesk(fresh(sample))}>Reset sample data</button>}</p> : <p>Working out the plan…</p>}</main>;

  const { plan } = desk;
  const setPlan = (p: Plan) => setDesk({ ...desk, plan: p });
  const setMode = (mode: Mode) => setDesk({ ...desk, mode });
  const editReport = (id: string, change: Partial<Engagement>) =>
    setPlan({ ...plan, engagements: plan.engagements.map((e) => (e.id === id ? { ...e, ...change } : e)) });
  const editEvidence = (id: string, change: Partial<Evidence>) =>
    setPlan({ ...plan, builds: plan.builds.map((b) => (b.id === id && b.evidence ? { ...b, evidence: { ...b.evidence, ...change } } : b)) });
  const apply = (p: Plan) => {
    lastBest.current = null;
    const order = p.builds.map((b) => b.id);
    setDesk({ plan: p, asked: order, mine: order, mode: "asked" });
  };
  const reset = () => { lastBest.current = null; if (sample) setDesk(fresh(sample)); else { setDesk(null); void load(); } };
  const wait = tightest(r);
  const total = r.reports.length;

  return (
    <main className={busy ? "busy" : ""} aria-busy={busy}>
      <header>
        <div>
          <h1>What should engineering build next, so the red-team reports go out on time?</h1>
          <p className="hint">Invented testing programme: {total} partner reports, {plan.builds.length} tools people want, {r.engineers[0]} engineers. {plan.weeks} weeks.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      {error && <p role="alert">{error} The figures below are from before this change.</p>}

      <div className={r.kept === total ? "verdict ok" : r.best ? "verdict wait" : "verdict late"}>
        <div>
          <strong>{r.kept} of {total} reports on time</strong>
          <p>
            {desk.mode === "asked" ? "This is the queue in the order people asked for it. " : desk.mode === "mine" ? "This is your own order. " : "This is the best order. "}
            {r.this_week.length ? <>This week: <b>{r.this_week.map((b) => `${b.engineers} on ${b.name}`).join(", ")}</b>. </> : "No engineer has work this week. "}
            {!r.best && wait && <>Most scenarios wait at <b>{wait.name.toLowerCase()}</b> ({wait.who.toLowerCase()}). </>}
          </p>
          {r.change && (r.change.gained.length > 0 || r.change.lost.length > 0) && (
            <p>Against the queue as asked: {r.change.gained.length > 0 && <>keeps {r.change.gained.join(", ")}. </>}{r.change.lost.length > 0 && <b>The price: {r.change.lost.join(", ")} is late.</b>}</p>
          )}
          {r.slip !== null && <p>{r.slip === 0 ? "No slack: if every build takes 10% longer, a report is lost." : r.slip === 100 ? "Holds even if every build takes twice as long." : `Holds if every build takes up to ${r.slip}% longer.`}
            {r.outcomes !== null && ` Compared ${r.outcomes.toLocaleString("en")} different outcomes${r.complete ? "" : ", then stopped: a better order may exist"}.`}</p>}
        </div>
        <div className="modes">
          <button className={desk.mode === "best" ? "on" : ""} onClick={() => setMode("best")}>Find the best order</button>
          <button className={desk.mode === "asked" ? "quiet on" : "quiet"} onClick={() => setMode("asked")}>Queue as asked</button>
          {(desk.mode === "mine" || desk.mine.join() !== desk.asked.join()) && <button className={desk.mode === "mine" ? "quiet on" : "quiet"} onClick={() => setMode("mine")}>My order</button>}
          <span role="status">{busy ? "Working it out…" : ""}</span>
        </div>
      </div>
      {changed && <p className="say wait" role="status">{changed}</p>}

      <Reports reports={r.reports} edit={editReport} />
      <Order r={r} setOrder={(mine) => setDesk({ ...desk, mine: withoutUnknown(mine, plan.builds), mode: "mine" })} />
      <Waiting r={r} />
      {r.trust.map((t) => <Grader key={t.id} t={t} sample={sample?.csv ?? ""} edit={editEvidence} />)}
      <People plan={plan} kept={r.kept} change={setPlan} />
      <MondayNote plan={plan} order={r.order} />
      <OwnPlan plan={plan} apply={apply} />
    </main>
  );
}
