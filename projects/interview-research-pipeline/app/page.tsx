"use client";
import { useState } from "react";
import type { Snapshot } from "@/lib/queue";

type Sc = { budget: "normal" | "tight" | "starved"; flaky: boolean; dead: boolean; crash: boolean };
type Ev = { rows: { cls: string; n: number; recall: number; precision: number }[]; total: number; pass: boolean };

const TOPIC_LABEL: Record<string, string> = {
  rounds: "Number of rounds", coding: "Coding round", design: "System design topics",
  behavioral: "Behavioral themes", comp: "Compensation", timeline: "Time to offer",
};
const BUDGET_USD = { normal: 0.06, tight: 0.02, starved: 0.001 };
const pct = (x: number) => `${Math.round(x * 100)}%`;
const mmss = (s: number) => `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;

export default function Page() {
  const [sc, setSc] = useState<Sc>({ budget: "normal", flaky: false, dead: false, crash: false });
  const [res, setRes] = useState<Snapshot | null>(null);
  const [busy, setBusy] = useState(false);
  const [ev, setEv] = useState<Ev | null>(null);
  const [broken, setBroken] = useState(false);

  async function run(next?: Partial<Sc>) {
    const s = { ...sc, ...next };
    setSc(s);
    setBusy(true);
    setRes(await (await fetch("/api/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(s) })).json());
    setBusy(false);
  }
  async function evaluate(breakIt: boolean) {
    setBroken(breakIt);
    setEv(await (await fetch(`/api/eval${breakIt ? "?break=staleness" : ""}`)).json());
  }

  return (
    <main>
      <h1>Interview research pipeline</h1>
      <p>Given a company and a role, the pipeline researches how its interview loop works from public sources and writes a report in which every line points at the passage it came from. This page runs the pipeline end to end on a small fictional corpus and shows what happens to the job queue, the cost and the facts when things go wrong.</p>
      <p className="mut">Target: Brightwater Logistics (fictional). The corpus has 11 documents from four source types, including a 2021 post, a course advertisement, and posts about a different company. Model tiers and durations are simulated; retrieval, grading, the queue and the budget are real code on Postgres.</p>

      <section>
        <h2>1. Run a research job</h2>
        <div className="row">
          <label>Budget{" "}
            <select value={sc.budget} onChange={(e) => setSc({ ...sc, budget: e.target.value as Sc["budget"] })}>
              {Object.entries(BUDGET_USD).map(([k, v]) => <option key={k} value={k}>{k} (${v})</option>)}
            </select>
          </label>
          <label><input type="checkbox" checked={sc.flaky} onChange={(e) => setSc({ ...sc, flaky: e.target.checked })} /> forum source rate-limits us</label>
          <label><input type="checkbox" checked={sc.dead} onChange={(e) => setSc({ ...sc, dead: e.target.checked })} /> review site is down</label>
          <label><input type="checkbox" checked={sc.crash} onChange={(e) => setSc({ ...sc, crash: e.target.checked })} /> worker crashes mid-run</label>
        </div>
        <div className="row">
          <button disabled={busy} onClick={() => run()}>{busy ? "Running..." : "Run the research job"}</button>
          <button className="alt" disabled={busy} onClick={() => run({ budget: "tight" })}>Try the tight budget</button>
          <button className="alt" disabled={busy} onClick={() => run({ crash: true })}>Crash a worker</button>
        </div>
      </section>

      {res && (
        <>
          <section>
            <h2>2. The run</h2>
            <p>
              <span className={`pill ${res.status === "complete" ? "ok" : "warn"}`}>{res.status}</span>{" "}
              simulated time <b>{mmss(res.seconds)}</b> · spent <b>${res.spent.toFixed(4)}</b> of ${res.budget} budget
            </p>
            <div className="scroll"><table>
              <thead><tr><th>Job</th><th>Status</th><th className="n">Attempts</th><th>Last error</th></tr></thead>
              <tbody>{res.jobs.map((j) => (
                <tr key={j.id}><td>{j.kind}{j.arg ? `:${j.arg}` : ""}</td>
                  <td><span className={`pill ${j.status === "done" ? "ok" : j.status === "dead" ? "bad" : "warn"}`}>{String(j.status)}</span></td>
                  <td className="n">{String(j.attempts)}</td><td className="mut">{j.error ? String(j.error) : ""}</td></tr>
              ))}</tbody>
            </table></div>
            <h2 style={{ marginTop: 14 }}>Event log</h2>
            <pre>{res.events.map((e) => `${String(Math.floor(Number(e.t) / 60)).padStart(2, "0")}:${String(Number(e.t) % 60).padStart(2, "0")}  ${e.level === "info" ? "   " : e.level === "warn" ? "WRN" : "ERR"}  ${e.msg}`).join("\n")}</pre>
          </section>

          <section>
            <h2>3. The report</h2>
            {res.summary ? <p><b>Summary</b> <span className="pill">{res.summary.tier} tier</span>: {res.summary.text}</p> : <p className="warn">No summary: the budget did not cover a writing call. The graded findings below are still complete for the topics that ran.</p>}
            {res.gaps.deadSources.length > 0 && <div className="alert warn">Coverage gap: source type {res.gaps.deadSources.join(", ")} was dead-lettered, so nothing from it is in this report.</div>}
            {res.gaps.skippedTopics.length > 0 && <div className="alert warn">Not researched (budget): {res.gaps.skippedTopics.join(", ")}.</div>}
            {Object.entries(res.findings).map(([topic, fs]) => (
              <div key={topic}>
                <h2 style={{ marginTop: 10 }}>{TOPIC_LABEL[topic]}</h2>
                <ul>{fs.map((f) => (
                  <li key={f.value}><b>{f.value}</b>{" "}
                    <span className={`pill ${f.status === "corroborated" ? "ok" : f.status === "conflict" ? "bad" : "warn"}`}>{f.status === "single" ? "one source" : f.status}</span>{" "}
                    <span className="mut">[{f.sources.join(", ")}]</span>
                    {f.rivals.length > 0 && <span className="mut"> · other reports: {f.rivals.join(", ")}</span>}
                    <div className="mut">&ldquo;{f.quote}&rdquo;</div></li>
                ))}</ul>
              </div>
            ))}
          </section>

          <section>
            <h2>4. Claims the code refused</h2>
            <p className="mut">The extraction step is allowed to be wrong. Code checks each claim before it reaches the report: is the quote really at that place in that source, is the source recent, is it about this company, is it an advertisement.</p>
            <div className="scroll"><table>
              <thead><tr><th>Source</th><th>Topic</th><th>Claim</th><th>Refused because</th></tr></thead>
              <tbody>{res.rejected.map((r, i) => (
                <tr key={i}><td>{r.docId}</td><td>{r.topic}</td><td>{r.value} <span className="mut">&ldquo;{r.quote}&rdquo;</span></td><td><span className="pill bad">{r.reason.replace(/_/g, " ")}</span></td></tr>
              ))}</tbody>
            </table></div>
          </section>

          <section>
            <h2>5. Cost</h2>
            <div className="scroll"><table>
              <thead><tr><th>Call</th><th>Tier</th><th className="n">Tokens in</th><th className="n">Tokens out</th><th className="n">Cost</th></tr></thead>
              <tbody>{res.ledger.map((l, i) => (
                <tr key={i}><td>{String(l.stage)}</td><td>{String(l.tier)}</td><td className="n">{String(l.tin)}</td><td className="n">{String(l.tout)}</td><td className="n">${Number(l.usd).toFixed(4)}</td></tr>
              ))}</tbody>
            </table></div>
            <p className="mut">A call is billed in the same database transaction that marks its job done, so a worker that dies mid-call is never billed and the retried job is billed once.</p>
          </section>
        </>
      )}

      <section>
        <h2>6. Does the grounding grader hold?</h2>
        <p className="mut">Every claim the extractor can produce from the corpus, plus doctored copies, with the right verdict known from how each case was built. This is a regression gate for the grader&rsquo;s rules, not an accuracy measure on real posts.</p>
        <div className="row">
          <button onClick={() => evaluate(false)}>Run the check</button>
          <button className="alt" onClick={() => evaluate(true)}>Break it: skip the staleness check</button>
        </div>
        {ev && (
          <>
            <p><span className={`pill ${ev.pass ? "ok" : "bad"}`}>{ev.pass ? "gate passes" : "gate blocks the change"}</span> {ev.total} cases{broken ? " · staleness check removed" : ""}</p>
            <div className="scroll"><table>
              <thead><tr><th>Class</th><th className="n">Cases</th><th className="n">Recall</th><th className="n">Precision</th></tr></thead>
              <tbody>{ev.rows.map((r) => (
                <tr key={r.cls}><td>{r.cls.replace(/_/g, " ")}</td><td className="n">{r.n}</td>
                  <td className={`n ${r.recall < 1 ? "bad" : ""}`}>{pct(r.recall)}</td><td className={`n ${r.precision < 1 ? "bad" : ""}`}>{pct(r.precision)}</td></tr>
              ))}</tbody>
            </table></div>
          </>
        )}
      </section>
    </main>
  );
}
