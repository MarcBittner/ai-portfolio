import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Findings, Plan, StudyForm, Tabs, Verdict } from "./Parts";
import type { Check, Choices, Lead, Problem, Release, Sample, Study, Workspace } from "./types";
import { headline, plural, shown } from "./view";

const STUDY: Study = { icd_prefix: "C34", age_min: 18, age_max: 75, treatment_days: 42, lab_min: 9, ecog_max: 1, min_patients: 40 };
const LEAD: Lead = { legal_days: 30, privacy_days: 5, hospital_days: 5 };

export type Desk = {
  id: string; ws: Workspace; resent: Sample["resent"]; choices: Choices; decisions: Record<string, string>;
  check: Check | null; pending: boolean; release: Release | null; problem: (Problem & { retry: boolean }) | null;
};

const fresh = (s: Sample): Desk => ({ id: s.id, ws: s.workspace, resent: s.resent, choices: {}, decisions: {}, check: null, pending: true,
  release: null, problem: null });
const asProblem = (e: unknown) => e instanceof ApiError ? { ...e.problem, retry: e.retry }
  : { where: "page", message: "something went wrong", retry: true };

export default function App() {
  const [desks, setDesks] = useState<Desk[]>([]);
  const [active, setActive] = useState("lakemoor");
  const [study, setStudy] = useState(STUDY);
  const [lead, setLead] = useState(LEAD);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<Problem | null>(null);
  const [round, setRound] = useState(0);
  const latest = useRef<Record<string, number>>({});

  const patch = useCallback((id: string, change: Partial<Desk>) =>
    setDesks((all) => all.map((d) => (d.id === id ? { ...d, ...change } : d))), []);

  const load = useCallback(async () => {
    try {
      const samples = await call<Sample[]>("samples");
      setFailed(null); setStudy(STUDY); setLead(LEAD); setActive("lakemoor");
      setDesks(samples.map(fresh)); setRound((n) => n + 1);
    } catch (e) { setFailed(asProblem(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  /** An older answer that arrives late must not replace a newer one. */
  const examine = useCallback(async (d: Desk, s: Study, l: Lead) => {
    const turn = (latest.current[d.id] = (latest.current[d.id] ?? 0) + 1);
    patch(d.id, { pending: true });
    try {
      const check = await call<Check>("check", { workspace: d.ws, choices: d.choices, study: s, lead: l });
      if (latest.current[d.id] === turn) patch(d.id, { check, pending: false, problem: null });
    } catch (e) { if (latest.current[d.id] === turn) patch(d.id, { pending: false, problem: asProblem(e) }); }
  }, [patch]);

  // New sample data or new study rules concern every hospital, the open one first.
  const now = useRef({ desks, active });
  now.current = { desks, active };
  useEffect(() => {
    if (!round) return;
    const timer = setTimeout(() => {
      const { desks: all, active: first } = now.current;
      [...all].sort((a, b) => Number(b.id === first) - Number(a.id === first)).forEach((d) => {
        patch(d.id, { release: null, decisions: {} });
        void examine(d, study, lead);
      });
    }, 250);
    return () => clearTimeout(timer);
  }, [round, study, lead, examine, patch]);

  const desk = desks.find((d) => d.id === active);
  if (!desk) return <main className="wait"><h1>Hospital data release desk</h1>
    {failed ? <p role="alert">{failed.where}: {failed.message}. <button onClick={() => void load()}>Try again</button></p>
      : <p>Loading three sample deliveries.</p>}</main>;

  const change = (over: Partial<Desk>) => {
    const next = { ...desk, release: null, decisions: {}, ...over };
    patch(desk.id, next);
    void examine(next, study, lead);
  };
  const ask = { workspace: desk.ws, choices: desk.check?.choices ?? desk.choices, study, lead };
  /** Applies an answer only if nothing was changed while the server worked on it. */
  const act = async <T,>(work: Promise<T>, apply: (got: T) => void) => {
    const turn = latest.current[desk.id];
    const still = () => latest.current[desk.id] === turn;
    setBusy(true);
    try { const got = await work; if (still()) apply(got); }
    catch (e) { if (still()) patch(desk.id, { problem: asProblem(e) }); } finally { setBusy(false); }
  };
  const doing = {
    terraform: () => void act(call<Partial<Workspace>>("terraform", ask), (got) => change({ ws: { ...desk.ws, ...got } })),
    sign: (finding: string) => void act(call<Partial<Workspace>>("sign", { ...ask, finding }),
      (got) => change({ ws: { ...desk.ws, ...got }, choices: ask.choices })),
    resend: () => desk.resent && change({ resent: null,
      ws: { ...desk.ws, manifest: desk.resent.manifest, files: { ...desk.ws.files, ...desk.resent.files } } }),
    release: () => void act(call<Release>("release", { ...ask, decisions: desk.decisions }),
      (release) => patch(desk.id, { release, problem: null })),
    decide: (note: string, how: string) => patch(desk.id, { decisions: { ...desk.decisions, [note]: how } }),
    retry: () => void examine(desk, study, lead),
  };
  const title = headline(desk.check, desk.release, desk.problem);

  return <>
    <header>
      <div><h1>Hospital data release desk</h1>
        <p className="ask">May this hospital's patient files go to the researchers?</p>
        <p>For whoever runs hospital data deliveries. It checks the files, the notes and the Terraform against the signed data use
          agreement. Pick a hospital, then settle what is open. All data is invented.</p></div>
      <button className="quiet" onClick={() => void load()}>Reset sample data</button>
      {failed && <p role="alert">Nothing was reset: {failed.message}. Press it again in a moment.</p>}
    </header>
    <main>
      <nav aria-label="Hospitals">{desks.map((d) => {
        const h = headline(d.check, d.release, d.problem);
        return <button key={d.id} className={`partner ${h.tone}`} aria-pressed={d.id === active} onClick={() => setActive(d.id)}>
          <strong>{d.ws.name}</strong>
          <span className="stamp">{{ hold: "Hold", ready: "Ready", released: "Cleared", busy: "Checking" }[h.tone]}</span>
          <small>{d.problem ? "Input needs a correction" : !d.check ? "" : d.release?.status === "released" ? "May go to the researchers"
            : `${plural(d.check.plan.days, "working day")} to release, ${shown(d.check.plan.eligible)} eligible patients`}</small>
        </button>;
      })}</nav>
      <Verdict desk={desk} title={title} need={study.min_patients} busy={busy || desk.pending} doing={doing} />
      <div className={desk.pending ? "columns stale" : "columns"} aria-busy={desk.pending}>
        <section aria-labelledby="held"><h2 id="held">What was signed, and what is there</h2>
          {desk.check && <Findings check={desk.check} />}</section>
        <aside>
          {desk.check && <Plan check={desk.check} picked={desk.choices} pick={(dim, id) => change({ choices: { ...desk.check!.choices, [dim]: id } })}
            best={() => change({ choices: {} })} />}
          <StudyForm key={round} study={study} setStudy={setStudy} lead={lead} setLead={setLead} desk={desk} />
        </aside>
      </div>
      <Tabs key={`${desk.id}-${round}`} desk={desk} save={(ws) => change({ ws })} />
    </main>
  </>;
}
