"use client";

import { useEffect, useState } from "react";

type Fix = { id: string; label: string; detail: string };
type Op = { id: string; title: string; story: string; budget: number; maxQueries: number; fixes: Fix[] };
type Row = { client: string; employees: number; work: number; queries: number; ms: number; answer: string; broken: string[] };
type Report = { passed: boolean; budget: number; maxQueries: number; rows: Row[]; sql: string[]; plan: string[] };

const TOUR = [
  { op: "register", fixes: [], text: "The pay register as it is today. The small client is fine. The large one reads far more than it shows." },
  { op: "register", fixes: ["index"], text: "A covering index helps a lot, but OFFSET still walks past every earlier line, so the large client stays over." },
  { op: "register", fixes: ["index", "keyset"], text: "Index plus paging by key: the same work for 200 employees as for 40,000, and the same lines." },
  { op: "precheck", fixes: ["index"], text: "The check before a run closes asks once per employee. Each query is cheap; 40,001 of them are not." },
  { op: "precheck", fixes: ["index", "setbased"], text: "One set query flags the same paychecks in a single round trip." },
  { op: "ytd", fixes: ["nightly"], text: "Stored totals cost almost nothing and are wrong: a correction came after the nightly job. Then try the other two fixes yourself." },
];

const n = (v: number) => v.toLocaleString("en-US");

export default function Desk() {
  const [ops, setOps] = useState<Op[]>([]);
  const [op, setOp] = useState<Op | null>(null);
  const [fixes, setFixes] = useState<string[]>([]);
  const [budget, setBudget] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [step, setStep] = useState<number | null>(null);

  useEffect(() => {
    fetch("/api/desk")
      .then((r) => r.json())
      .then((d) => {
        setOps(d.ops);
        setOp(d.ops[0]);
        setBudget(String(d.ops[0].budget));
      })
      .catch(() => setError("The desk did not load. Reload the page."));
  }, []);

  async function measure(o: Op, chosen: string[], limit: string) {
    setBusy(true);
    setError("");
    setReport(null);
    try {
      const q = new URLSearchParams({ op: o.id, fixes: chosen.join(","), budget: limit.replace(/[, ]/g, "") });
      const r = await fetch(`/api/run?${q}`);
      const body = await r.json();
      if (r.ok) setReport(body);
      else setError(body.error ?? "That did not work.");
    } catch {
      setError("The measurement did not come back. Press Measure again.");
    }
    setBusy(false);
  }

  function pick(o: Op, chosen: string[] = []) {
    setOp(o);
    setFixes(chosen);
    setBudget(String(o.budget));
    setReport(null);
    setError("");
  }

  function tour(i: number | null) {
    setStep(i);
    if (i === null) return;
    const o = ops.find((x) => x.id === TOUR[i].op)!;
    pick(o, TOUR[i].fixes);
    measure(o, TOUR[i].fixes, String(o.budget));
  }

  return (
    <>
      {step === null ? (
        <button className="primary" onClick={() => tour(0)} disabled={!ops.length}>
          Start the guided tour
        </button>
      ) : (
        <section className="tour" aria-live="polite">
          <strong>
            Step {step + 1} of {TOUR.length}
          </strong>
          <p>{TOUR[step].text}</p>
          <button className="primary" disabled={busy} onClick={() => tour(step + 1 < TOUR.length ? step + 1 : null)}>
            {step + 1 < TOUR.length ? "Next" : "Finish"}
          </button>{" "}
          <button onClick={() => tour(null)}>Close tour</button>
        </section>
      )}

      <h2>Task</h2>
      <div className="tasks">
        {ops.map((o) => (
          <button key={o.id} aria-pressed={op?.id === o.id} disabled={busy} onClick={() => pick(o)}>
            {o.title}
          </button>
        ))}
      </div>

      {op && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            measure(op, fixes, budget);
          }}
        >
          <p>{op.story}</p>
          <fieldset disabled={busy}>
            <legend>Fixes to apply</legend>
            {op.fixes.map((f) => (
              <label key={f.id} className="fix">
                <input
                  type="checkbox"
                  checked={fixes.includes(f.id)}
                  onChange={(e) => {
                    setFixes(e.target.checked ? [...fixes, f.id] : fixes.filter((x) => x !== f.id));
                    setReport(null);
                  }}
                />
                <span>
                  {f.label}
                  <small>{f.detail}</small>
                </span>
              </label>
            ))}
          </fieldset>
          <label htmlFor="budget">Work budget per client (also: at most {op.maxQueries} query)</label>
          <div className="actions">
            <input
              id="budget"
              inputMode="numeric"
              value={budget}
              onChange={(e) => {
                setBudget(e.target.value);
                setReport(null);
              }}
            />
            <button className="primary" disabled={busy}>
              {busy ? "Measuring…" : "Measure"}
            </button>
          </div>
        </form>
      )}

      {error && (
        <p className="bad" role="alert">
          {error}
        </p>
      )}

      {report && (
        <section aria-live="polite">
          <p className={`verdict ${report.passed ? "good" : "bad"}`}>
            {report.passed ? "Release allowed: all three clients are inside the budget." : "Release blocked."}
          </p>
          <table>
            <thead>
              <tr>
                <th>Employees</th>
                <th>Work</th>
                <th>Queries</th>
                <th>ms</th>
              </tr>
            </thead>
            {report.rows.map((r) => (
              <tbody key={r.client}>
                <tr>
                  <td>{n(r.employees)}</td>
                  <td>{n(r.work)}</td>
                  <td>{n(r.queries)}</td>
                  <td>{r.ms}</td>
                </tr>
                <tr className="note">
                  <td colSpan={4}>
                    <span className={r.broken.length ? "bad" : "good"}>{r.broken.length ? `✗ ${r.broken.join(", ")}` : "✓ inside the budget"}</span>
                    <small>
                      {r.client}: {r.answer}
                    </small>
                  </td>
                </tr>
              </tbody>
            ))}
          </table>
          <h2>SQL that ran (large client)</h2>
          {report.sql.map((s) => (
            <pre key={s}>{s}</pre>
          ))}
          <h2>Query plan</h2>
          <pre>{report.plan.join("\n")}</pre>
        </section>
      )}
    </>
  );
}
