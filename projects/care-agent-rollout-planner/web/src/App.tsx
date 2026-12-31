import { useCallback, useEffect, useState } from "react";

type System = { id: string; name: string; how: string; api: boolean; phi: boolean; baa: boolean };
type Process = {
  id: string; name: string; team: string; cases: number; minutes: number; share: number;
  review_minutes: number; systems: string[]; writes: boolean;
};
type Row = Process & { hours: number; value: number; wave: string; wave_name: string; reasons: string[]; needs: string[] };
type Plan = { rows: Row[]; hours: Record<string, number>; monthly_value: number; payback_months: number | null; proposal: string };
type Case = { case: string; agent: string; record: string };
type Verdict = { accuracy: number; wrong: string[]; harmful: string[]; verdict: string; why: string; hours_to_report: number };
type Sample = { org: string; systems: System[]; processes: Process[]; sample: Case[] };
type Tab = "work" | "plan" | "check";

const TOUR: { tab: Tab; text: string }[] = [
  { tab: "work", text: "The discovery notes: six processes and the systems they touch. Change any number. Office chat holds patient data with no signed agreement." },
  { tab: "plan", text: "Each process gets a wave and a reason. Hours are counted after the time a person spends checking." },
  { tab: "plan", text: "Below the table is the one-page proposal for leadership, ready to copy." },
  { tab: "check", text: "Before hours are reported, compare a week of agent answers with the record. Fix the wrong ones and watch the verdict change." },
];

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const j = await r.json().catch(() => null);
  if (!r.ok || !j) throw new Error(Array.isArray(j?.detail) ? j.detail.join("; ") : "The server did not answer. Try again.");
  return j as T;
}

function Num({ label, value, onChange, max }: { label: string; value: number; onChange: (n: number) => void; max?: number }) {
  return (
    <label className="num">
      <span>{label}</span>
      <input type="number" inputMode="decimal" min={0} max={max} value={Number.isNaN(value) ? "" : value}
        onChange={(e) => onChange(e.target.value === "" ? NaN : Number(e.target.value))} />
    </label>
  );
}

export function App() {
  const [base, setBase] = useState<Sample>();
  const [systems, setSystems] = useState<System[]>([]);
  const [procs, setProcs] = useState<Process[]>([]);
  const [cases, setCases] = useState<Case[]>([]);
  const [rate, setRate] = useState(32);
  const [fee, setFee] = useState(40000);
  const [target, setTarget] = useState(90);
  const [plan, setPlan] = useState<Plan>();
  const [verdict, setVerdict] = useState<Verdict>();
  const [tab, setTab] = useState<Tab>("work");
  const [step, setStep] = useState(-1);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [name, setName] = useState("");

  const load = useCallback((s: Sample) => {
    setSystems(s.systems); setProcs(s.processes); setCases(s.sample);
    setRate(32); setFee(40000); setTarget(90);
  }, []);
  const start = useCallback(() => {
    setError("");
    call<Sample>("/api/sample").then((s) => { setBase(s); load(s); }).catch((e: Error) => setError(e.message));
  }, [load]);
  useEffect(start, [start]);

  const hours = plan?.rows.find((r) => r.id === "eligibility")?.hours ?? 0;
  useEffect(() => {
    if (!base) return;
    const t = setTimeout(async () => {
      try {
        const p = await call<Plan>("/api/plan", { processes: procs, systems, rate, fee });
        setPlan(p); setError(""); setCopied(false);
      } catch (e) { setError((e as Error).message); }
    }, 250);
    return () => clearTimeout(t);
  }, [base, procs, systems, rate, fee]);
  useEffect(() => {
    if (!cases.length) return;
    call<Verdict>("/api/check", { sample: cases, target, hours })
      .then((v) => { setVerdict(v); }).catch((e: Error) => { setVerdict(undefined); setError(e.message); });
  }, [cases, target, hours]);

  const go = (i: number) => {
    setStep(i);
    if (i >= 0) { setTab(TOUR[i].tab); window.scrollTo(0, 0); }
  };
  const edit = (id: string, change: Partial<Process>) => setProcs((ps) => ps.map((p) => (p.id === id ? { ...p, ...change } : p)));
  const add = () => {
    if (!name.trim()) return setError("name: give the process a name first.");
    setProcs((ps) => [...ps, { id: `own${Date.now() % 1e9}`, name: name.trim().slice(0, 80), team: "Added", cases: 500,
      minutes: 8, share: 0.7, review_minutes: 1, systems: ["ehr"], writes: false }]);
    setName("");
  };

  return (
    <main>
      <header>
        <h1>Which work should an agent take on first?</h1>
        <p>A rollout planner for a clinic group. {base?.org ?? "A made-up organisation"}: all data is made up, and no model is called.</p>
        <button onClick={() => go(0)}>Take the guided tour</button>
      </header>
      {step >= 0 && (
        <aside className="tour" role="status">
          <p><b>Step {step + 1} of {TOUR.length}.</b> {TOUR[step].text}</p>
          <div>
            {step > 0 && <button onClick={() => go(step - 1)}>Back</button>}
            {step < TOUR.length - 1 && <button onClick={() => go(step + 1)}>Next</button>}
            <button onClick={() => go(-1)}>Close tour</button>
          </div>
        </aside>
      )}
      <nav>
        {([["work", "1. The work"], ["plan", "2. Rollout plan"], ["check", "3. Check the agent"]] as [Tab, string][]).map(([t, l]) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>{l}</button>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error} {!base && <button onClick={start}>Retry</button>}</p>}
      {!base && !error && <p>Loading…</p>}

      {base && tab === "work" && (
        <>
          <h2>Systems</h2>
          {systems.map((s) => (
            <section key={s.id} className="card">
              <b>{s.name}</b> <small>{s.how}{s.phi ? " · holds patient data" : " · no patient data"}</small>
              {s.phi && (
                <label className="tick">
                  <input type="checkbox" checked={s.baa}
                    onChange={(e) => setSystems((ss) => ss.map((x) => (x.id === s.id ? { ...x, baa: e.target.checked } : x)))} />
                  Business associate agreement signed
                </label>
              )}
            </section>
          ))}
          <h2>Processes</h2>
          {procs.length === 0 && <p>No processes yet. Add one below or reset the example.</p>}
          {procs.map((p) => (
            <section key={p.id} className="card">
              <b>{p.name}</b> <small>{p.team} · {p.systems.map((i) => systems.find((s) => s.id === i)?.name).join(", ")}</small>
              <div className="nums">
                <Num label="Cases a month" value={p.cases} onChange={(n) => edit(p.id, { cases: n })} />
                <Num label="Minutes each" value={p.minutes} onChange={(n) => edit(p.id, { minutes: n })} />
                <Num label="Agent can do, %" value={Math.round(p.share * 100)} max={100} onChange={(n) => edit(p.id, { share: n / 100 })} />
                <Num label="Minutes to check" value={p.review_minutes} onChange={(n) => edit(p.id, { review_minutes: n })} />
              </div>
              <div className="row">
                <label className="tick"><input type="checkbox" checked={p.writes} onChange={(e) => edit(p.id, { writes: e.target.checked })} />Changes a record</label>
                <label>Also touches{" "}
                  <select value="" onChange={(e) => e.target.value && edit(p.id, { systems: [...p.systems, e.target.value] })}>
                    <option value="">add a system</option>
                    {systems.filter((s) => !p.systems.includes(s.id)).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </select>
                </label>
                <button onClick={() => setProcs((ps) => ps.filter((x) => x.id !== p.id))}>Remove</button>
              </div>
            </section>
          ))}
          <div className="row">
            <input aria-label="New process name" placeholder="New process name" value={name} onChange={(e) => setName(e.target.value)} />
            <button onClick={add}>Add process</button>
            <button onClick={() => { load(base); setError(""); }}>Reset example</button>
          </div>
        </>
      )}

      {base && tab === "plan" && plan && (
        <>
          <div className="nums">
            <Num label="Loaded cost per hour, $" value={rate} onChange={setRate} />
            <Num label="Phase 1 fee, $" value={fee} onChange={setFee} />
          </div>
          <p className="big">
            {plan.hours.now} hours a month ready now · ${plan.monthly_value.toLocaleString("en-US")} a month ·{" "}
            {plan.payback_months === null ? "no payback yet" : `fee paid back in ${plan.payback_months} months`}
          </p>
          {plan.rows.map((r) => (
            <section key={r.id} className={`card ${r.wave}`}>
              <span className="tag">{r.wave_name}</span> <b>{r.name}</b> <small>{r.hours} h a month</small>
              <p>{r.reasons.join(" ")}</p>
              {r.needs.length > 0 && <ul>{r.needs.map((n) => <li key={n}>{n}</li>)}</ul>}
            </section>
          ))}
          <h2>Proposal</h2>
          <pre>{plan.proposal}</pre>
          <button onClick={() => navigator.clipboard.writeText(plan.proposal).then(() => setCopied(true), () => setError("Copy was refused. Select the text instead."))}>
            {copied ? "Copied" : "Copy proposal"}
          </button>
        </>
      )}

      {base && tab === "check" && (
        <>
          <h2>Trial week: coverage checks</h2>
          <p>Twenty answers from the agent beside what the record says. Change an agent answer to see what a fix does.</p>
          <div className="nums"><Num label="Agreed accuracy, %" value={target} max={100} onChange={setTarget} /></div>
          {verdict && (
            <section className={`card verdict ${verdict.verdict}`} aria-live="polite">
              <span className="tag">{verdict.verdict === "widen" ? "Widen" : verdict.verdict === "hold" ? "Hold" : "Stop"}</span>{" "}
              <b>{verdict.accuracy}% match the record</b>
              <p>{verdict.why}</p>
              <p>Hours to report to leadership: {verdict.hours_to_report}</p>
              <button onClick={() => setCases((cs) => cs.map((c) => ({ ...c, agent: c.record })))}>Apply the fix to all wrong answers</button>{" "}
              <button onClick={() => setCases(base.sample)}>Reset sample</button>
            </section>
          )}
          <table>
            <thead><tr><th>Case</th><th>Agent said</th><th>Record says</th></tr></thead>
            <tbody>
              {cases.map((c, i) => (
                <tr key={c.case} className={verdict?.wrong.includes(c.case) ? "bad" : ""}>
                  <td>{c.case}</td>
                  <td>
                    <select aria-label={`Agent answer ${c.case}`} value={c.agent}
                      onChange={(e) => setCases((cs) => cs.map((x, j) => (j === i ? { ...x, agent: e.target.value } : x)))}>
                      {["active", "inactive", "needs referral"].map((v) => <option key={v}>{v}</option>)}
                    </select>
                  </td>
                  <td>{c.record}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </main>
  );
}
