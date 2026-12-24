import { useCallback, useEffect, useRef, useState } from "react";
import { call, download } from "./api";
import { Detail } from "./Detail";
import { Inputs } from "./Inputs";
import type { Acceptance, Ask, Result, Sample, Step, Target } from "./types";
import { alarm, caseWord, diff, headline, pace, sign } from "./view";

interface Work { policy: string; name: string; target: string; days: number; accepted: Acceptance[] }
interface Own { log?: string; logName?: string; org?: string }
const KEEP = "perimeter-work-1";
const start = (s: Sample): Work => ({
  policy: s.policy, name: s.policy_name, target: "ou-production", days: 45, accepted: [],
});

function kept(s: Sample): Work {
  try {
    const w = JSON.parse(localStorage.getItem(KEEP) ?? "null") as Work | null;
    if (w && typeof w.policy === "string" && Array.isArray(w.accepted) && s.targets.some((t) => t.id === w.target)) return w;
  } catch { /* An unreadable copy is the same as none. */ }
  return start(s);
}

export default function App() {
  const [sample, setSample] = useState<Sample>();
  const [targets, setTargets] = useState<Target[]>([]);
  const [work, setWork] = useState<Work>();
  const [past, setPast] = useState<Work[]>([]);
  const [first, setFirst] = useState("");
  const [own, setOwn] = useState<Own>({});
  const [result, setResult] = useState<Result>();
  const [steps, setSteps] = useState<Step[]>([]);
  const [pick, setPick] = useState<string>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);

  const ask = (w: Work, o: Own): Ask => ({
    policy: w.policy, policy_name: w.name, target: w.target, days: w.days, accepted: w.accepted, org: o.org, log: o.log,
  });

  const replay = useCallback(async (w: Work, o: Own): Promise<boolean> => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await call<Result>("/api/replay", ask(w, o));
      if (mine !== turn.current) return false;
      setResult(r);
      setError("");
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const load = useCallback(async (fresh: boolean) => {
    try {
      const s = await call<Sample>("/api/sample");
      const w = fresh ? start(s) : kept(s);
      if (fresh) localStorage.removeItem(KEEP);
      setSample(s); setTargets(s.targets); setFirst(s.policy); setWork(w); setPast([]); setOwn({}); setSteps([]);
      setPick(undefined);
      await replay(w, {});
    } catch (e) { setError((e as Error).message); }
  }, [replay]);

  useEffect(() => { void load(false); }, [load]);
  useEffect(() => { if (work) localStorage.setItem(KEEP, JSON.stringify(work)); }, [work]);

  if (!work || !sample)
    return <main><p role="status">{error || "Replaying the sample log..."}</p>
      {error && <button onClick={() => void load(false)}>Try again</button>}</main>;

  const change = async (next: Partial<Work>, o: Own = own) => {
    const w = { ...work, ...next };
    if (await replay(w, o)) {
      if (JSON.stringify(w) !== JSON.stringify(work)) setPast((p) => [...p.slice(-29), work]);
      setWork(w);
      setSteps([]);
      return true;
    }
    return false;
  };
  const undo = async () => {
    const w = past[past.length - 1];
    if (w && (await replay(w, own))) { setWork(w); setPast((p) => p.slice(0, -1)); setSteps([]); }
  };
  const safe = async () => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await call<{ policy: string; steps: Step[]; result: Result }>("/api/apply-safe", ask(work, own));
      if (mine !== turn.current) return;
      if (r.steps.length) { setPast((p) => [...p, work]); setWork({ ...work, policy: r.policy }); }
      setSteps(r.steps.length ? r.steps : [{ for: "Nothing changed", label: "no safe repair is left", detail: "" }]);
      setResult(r.result);
      setError("");
    } catch (e) { if (mine === turn.current) setError((e as Error).message); }
    finally { if (mine === turn.current) setBusy(false); }
  };
  const save = (path: string, name: string) =>
    download(path, ask(work, own), name).then(() => setError(""), (e: Error) => setError(e.message));

  const target = targets.find((t) => t.id === work.target);
  const short = target?.name.split(" / ").pop() ?? work.target;
  const lines = diff(first, work.policy);
  const failing = result?.must_work.find((c) => c.name === pick && c.bad);
  const group = failing ? undefined : result?.groups.find((g) => g.id === pick) ?? result?.groups[0];
  const repairable = result && (result.groups.some((g) => g.status === "refused" && g.listed)
    || result.must_work.some((c) => c.bad) || result.holds.some((h) => h.includes("never matches")));

  return (
    <main aria-busy={busy}>
      <header>
        <p className="title">Data perimeter replay gate</p>
        <button className="quiet" onClick={() => void load(true)}>Reset sample data</button>
      </header>
      <h1>Can this service control policy go on {short}?</h1>
      <p className="lead">
        It should stop stolen keys and outside buckets. It must not stop the backup. Each logged call is replayed
        through the policy before anyone attaches it.
      </p>

      <div className="controls">
        <label>Attach to
          <select value={work.target} onChange={(e) => void change({ target: e.target.value })}>
            {targets.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </label>
        <label>Log window
          <select value={work.days} onChange={(e) => void change({ days: Number(e.target.value) })}>
            {[...new Set([7, 14, 30, 45, 90, 365, work.days])].sort((a, b) => a - b)
              .map((d) => <option key={d} value={d}>last {d} days</option>)}
          </select>
        </label>
        <button onClick={() => void safe()} disabled={busy || !repairable}>Apply the safe repairs</button>
        <button className="quiet" onClick={() => void undo()} disabled={busy || !past.length}>Undo last change</button>
      </div>

      {error && <p role="alert">{error}{result && " What you see below is the last answer that worked."}</p>}

      {result && <>
        <section className={result.go ? "verdict go" : "verdict hold"} aria-live="polite">
          <h2>{headline(result.go, short)}</h2>
          {result.go
            ? <p>Every listed workload was seen and keeps working, every theft path is closed, and each remaining refusal is signed.</p>
            : <ul>{result.holds.map((h) => <li key={h}>{h}</li>)}</ul>}
          <p className="fine">
            {result.counts.judged.toLocaleString("en-US")} calls replayed
            {own.log ? ` from ${own.logName ?? "your log"}` : ""},{" "}
            {result.counts.refused.toLocaleString("en-US")} would be refused.{" "}
            {result.counts.already_failing} already fail today and are not counted.{" "}
            {result.counts.exempt} are outside the reach of these policies.
            {result.disagree > 0 && ` ${result.disagree} worked although the attached policies in the map refuse them, so the map may be out of date.`}
          </p>
        </section>

        {steps.length > 0 && <section className="steps">
          <h2>What was repaired</h2>
          <ol>{steps.map((s, i) => <li key={i}><strong>{s.for}</strong>: {s.label}. {s.detail}</li>)}</ol>
        </section>}

        <div className="columns">
          <div>
          <section>
            <h2>Works today, would be refused</h2>
            {result.groups.length === 0
              ? <p>No successful call in this window would be refused.</p>
              : <div className="scroll"><table>
                  <thead><tr><th>Caller</th><th>Runs</th><th>If it stops</th><th>Data</th><th>Outcome</th></tr></thead>
                  <tbody>{result.groups.map((g) => (
                    <tr key={g.id} className={g === group ? "picked" : ""}>
                      <td><button className="link" aria-pressed={g === group} onClick={() => setPick(g.id)}>{g.name}</button>
                        <small>{g.owner ?? "not on the workload list"}</small></td>
                      <td>{pace(g.gap_hours)}<small>{g.calls} calls</small></td>
                      <td className={g.on_failure}>{alarm(g)}</td>
                      <td>{g.data ?? "not stated"}</td>
                      <td className={g.status}>{g.status === "unknown" ? "Cannot tell" : g.status === "accepted" ? "Refused, signed" : "Refused"}</td>
                    </tr>))}
                  </tbody></table></div>}
            {result.gaps.length > 0 && <div className="gap">
              {result.gaps.map((g) => <p key={g.name}><strong>{g.name}</strong> ({g.owner}) runs {pace(g.every_hours)} and has
                no successful call in this window. Widen the window, or this answer is a guess.</p>)}
            </div>}
          </section>
          {(group || failing) && <Detail key={`${failing?.name ?? group?.id} ${work.policy}`} group={group} failing={failing}
            ask={ask(work, own)}
            onRepair={(policy) => void change({ policy })}
            onSign={(a) => void change({ accepted: sign(work.accepted, a) })}
            onUnsign={(caller) => void change({ accepted: work.accepted.filter((a) => a.caller !== caller) })} />}
          </div>

          <section>
            <h2>Must not work</h2>
            <ul className="cases">{result.theft.map((c) => (
              <li key={c.name}><b className={c.bad ? "bad" : "ok"}>{caseWord(c, true)}</b>
                <span>{c.name}<small>{c.bad ? c.stopped_by || c.why : c.stopped_by}</small></span></li>))}</ul>
            {!result.theft.length && <p>No theft case is listed for this target.</p>}
            <h2>Must keep working</h2>
            <ul className="cases">{result.must_work.map((c) => (
              <li key={c.name}><b className={c.bad ? "bad" : "ok"}>{caseWord(c, false)}</b>
                <span>{c.bad ? <button className="link" onClick={() => setPick(c.name)}>{c.name}</button> : c.name}
                  <small>{c.bad ? c.stopped_by : c.why}</small></span></li>))}</ul>
            {!result.must_work.length && <p>No such case is listed for this target.</p>}
          </section>
        </div>

        <section>
          <h2>Changes to the draft</h2>
          {lines.length === 0 ? <p>None yet. This is the draft as it was handed in.</p>
            : <pre className="diff">{lines.map((l, i) => (
                <span key={i} className={l.mark === "+" ? "add" : l.mark === "-" ? "del" : ""}>{l.mark} {l.text}{"\n"}</span>))}</pre>}
        </section>

        <section>
          <h2>Release</h2>
          <div className="row">
            <button disabled={!result.go || busy} onClick={() => void save("/api/terraform", "perimeter.tf")}>Download Terraform</button>
            <button className="quiet" onClick={() => void save("/api/record", "change-record.md")}>Download change record</button>
          </div>
          <p className="fine">{result.go
            ? "The Terraform holds this exact policy, its attachment and a switch to roll back."
            : "Terraform is released only on a yes. The change record can be saved at any time and says why it is on hold."}</p>
        </section>
      </>}

      <Inputs policy={work.policy} org={own.org ?? sample.org} ownLog={own.logName} busy={busy}
        onPolicy={async (text) => {
          try {
            const p = await call<{ policy: string; name: string | null; target: string | null }>("/api/policy", { text });
            const known = p.target && targets.some((t) => t.id === p.target) ? p.target : work.target;
            if (await change({ policy: p.policy, name: p.name ?? work.name, target: known }) && p.name) setFirst(p.policy);
          } catch (e) { setError((e as Error).message); }
        }}
        onLog={async (log, logName) => { const o = { ...own, log, logName }; if (await change({}, o)) setOwn(o); }}
        onOrg={async (org) => {
          try {
            const r = await call<{ targets: Target[] }>("/api/organization", { text: org });
            const o = { ...own, org };
            const t = r.targets.some((x) => x.id === work.target) ? work.target : r.targets[0].id;
            if (await change({ target: t }, o)) { setOwn(o); setTargets(r.targets); }
          } catch (e) { setError((e as Error).message); }
        }} />
      <footer>All accounts, roles and calls are invented. Your input is judged in memory and not stored on the server.
        Your policy and signatures stay in this browser until you reset.</footer>
    </main>
  );
}
