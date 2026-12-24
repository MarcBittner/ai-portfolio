import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Grader } from "./Grader";
import { Order } from "./Order";
import { MondayNote, OwnPlan } from "./Papers";
import { People } from "./People";
import { Reports } from "./Reports";
import type { Engagement, Evidence, Mode, Plan, Result } from "./types";
import { adviceChange, slack, tightest, withoutUnknown } from "./view";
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
  const [shown, setShown] = useState<{ desk: Desk; r: Result } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [changed, setChanged] = useState("");
  const [epoch, setEpoch] = useState(0);
  const accepted = useRef<Desk | null>(null);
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
      accepted.current = d; setShown({ desk: d, r: next }); setError("");
      // Only a plan the server accepted is kept, so a reload cannot bring back a refused one.
      try { sessionStorage.setItem(KEEP, JSON.stringify(d)); } catch { /* a private window may refuse; the plan then lives until reload */ }
    } catch (e) {
      if (mine !== turn.current) return;
      setError((e as Error).message);
      // Back to the plan on screen: a refused value must not stay hidden in the next request.
      const back = accepted.current;
      if (back) setDesk((now) => (now === d ? back : now));
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (!desk || desk === accepted.current) return;
    const t = setTimeout(() => void solve(desk), accepted.current ? 350 : 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [desk, solve]);

  if (!desk || !shown) return <main>{error ? <p role="alert">{error} <button onClick={() => (desk ? void solve(desk) : void load())}>Try again</button> {sample && <button className="quiet" onClick={() => setDesk(fresh(sample))}>Reset sample data</button>}</p> : <p>Working out the plan…</p>}</main>;

  const { plan } = desk;
  const { r } = shown;
  const { mode } = shown.desk;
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
  const reset = () => { setEpoch(epoch + 1); lastBest.current = null; if (sample) setDesk(fresh(sample)); else { setDesk(null); void load(); } };
  const wait = tightest(r);
  const total = r.reports.length;

  return (
    <main className={busy ? "busy" : ""} aria-busy={busy}>
      <header>
        <div>
          <h1>What should engineering build next, so the red-team reports go out on time?</h1>
          <p className="hint">For the head of engineering of a team that red-teams AI models. This plan: {total} reports with fixed dates, {plan.builds.length} tools people want, {r.engineers[0]} {r.engineers[0] === 1 ? "engineer" : "engineers"} this week, {plan.weeks} weeks. The sample is invented.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      {error && <p role="alert">{error.replace(/\.?$/, ".")} The change was not made. The plan on screen still stands.</p>}

      <div className={r.kept === total ? "verdict ok" : r.best ? "verdict wait" : "verdict late"}>
        <div>
          <strong>{r.kept} of {total} reports on time</strong>
          <p>
            {mode === "asked" ? "This is the queue in the order people asked for it. " : mode === "mine" ? "This is your own order. " : "This is the best order. "}
            {r.this_week.length ? <>This week: <b>{r.this_week.map((b, n) => `${b.engineers}${n ? "" : b.engineers === 1 ? " engineer" : " engineers"} on ${b.name}`).join(", ")}</b>. </> : "No engineer has work this week. "}
            {!r.best && wait && <>Most scenarios wait at <b>{wait.name.toLowerCase()}</b> ({wait.who.toLowerCase()}). </>}
          </p>
          {r.change && (r.change.gained.length > 0 || r.change.lost.length > 0) && (
            <p>Against the queue as asked: {r.change.gained.length > 0 && <>keeps {r.change.gained.join(", ")}. </>}{r.change.lost.length > 0 && <b>The price: {r.change.lost.join(", ")} {r.change.lost.length > 1 ? "are" : "is"} late.</b>}</p>
          )}
          {(r.slip !== null || r.outcomes !== null) && <p>{slack(r)}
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

      <Reports plan={plan} reports={r.reports} edit={editReport} />
      <Order r={r} order={desk.mode === "mine" ? desk.mine : r.order} setOrder={(mine) => setDesk({ ...desk, mine: withoutUnknown(mine, plan.builds), mode: "mine" })} />
      <Waiting r={r} />
      {r.trust.map((t) => <Grader key={`${t.id} ${epoch}`} t={t} sample={sample?.csv ?? ""} edit={editEvidence} />)}
      <People plan={plan} kept={r.kept} change={setPlan} />
      <MondayNote plan={shown.desk.plan} order={r.order} />
      <OwnPlan key={epoch} plan={plan} apply={apply} />
    </main>
  );
}
