import { useEffect, useRef, useState } from "react";
import type { EvalReport, RepeatReport, Score } from "../../src/evals";
import type { CheckResult, Goal, Rule, RuleId, RunEvent, Table } from "../../src/types";
import { Artifact } from "./Artifact";

const session = (() => {
  const key = "workspace-session";
  const saved = localStorage.getItem(key);
  if (saved) return saved;
  const made = Math.random().toString(36).slice(2) + Date.now().toString(36);
  localStorage.setItem(key, made);
  return made;
})();

const url = (path: string, params: Record<string, string | number> = {}) =>
  `${path}?${new URLSearchParams({ session, ...Object.fromEntries(Object.entries(params).map(([k, v]) => [k, String(v)])) })}`;

async function json<T>(input: string, init?: RequestInit): Promise<T> {
  const res = await fetch(input, init);
  if (!res.ok) throw new Error(`request failed (${res.status})`);
  return res.json() as Promise<T>;
}

interface View {
  steps: Extract<RunEvent, { type: "agent" | "handoff" }>[];
  table?: Table;
  draft?: { attempt: number; text: string; source: string };
  checks?: CheckResult[];
  status?: "published" | "held";
}

export function App() {
  const [goals, setGoals] = useState<Goal[]>([]);
  const [labels, setLabels] = useState<Record<string, string>>({});
  const [goal, setGoal] = useState("revenue-by-region");
  const [seed, setSeed] = useState(1);
  const [view, setView] = useState<View>();
  const [running, setRunning] = useState(false);
  const [rules, setRules] = useState<Rule[]>([]);
  const [ruleId, setRuleId] = useState<RuleId>("show-change");
  const [note, setNote] = useState("");
  const [repeats, setRepeats] = useState<RepeatReport>();
  const [report, setReport] = useState<EvalReport>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const stream = useRef<EventSource>();

  useEffect(() => {
    json<{ goals: Goal[]; ruleLabels: Record<string, string> }>("/api/goals")
      .then((d) => {
        setGoals(d.goals);
        setLabels(d.ruleLabels);
      })
      .catch((e: Error) => setError(e.message));
    json<Rule[]>(url("/api/rules")).then(setRules).catch((e: Error) => setError(e.message));
    return () => stream.current?.close();
  }, []);

  const reset = () => {
    stream.current?.close();
    setRunning(false);
    setView(undefined);
    setRepeats(undefined);
    setReport(undefined);
    setError("");
  };

  const run = () => {
    stream.current?.close();
    setError("");
    setRunning(true);
    setView({ steps: [] });
    const source = new EventSource(url("/api/run", { goal, seed }));
    stream.current = source;
    source.onmessage = (message) => {
      const event = JSON.parse(message.data) as RunEvent;
      setView((v = { steps: [] }) => {
        if (event.type === "agent" || event.type === "handoff") return { ...v, steps: [...v.steps, event] };
        if (event.type === "table") return { ...v, table: event.table };
        if (event.type === "draft") return { ...v, draft: event, checks: undefined };
        if (event.type === "checks") return { ...v, checks: event.results };
        return { ...v, status: event.run.status };
      });
      if (event.type === "done") {
        source.close();
        setRunning(false);
      }
    };
    source.onerror = () => {
      source.close();
      setRunning(false);
      setError("The run stream was interrupted. Press Run agents again.");
    };
  };

  const work = async <T,>(label: string, task: () => Promise<T>, done: (value: T) => void) => {
    setBusy(label);
    setError("");
    try {
      done(await task());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const changeRules = (next: Rule[]) => {
    setRules(next);
    setReport(undefined);
    setRepeats(undefined);
  };

  const scoreRow = (name: string, s: Score) => (
    <tr>
      <th>{name}</th>
      <td>
        {s.published} of {s.total}
      </td>
      <td>{Object.entries(s.failures).map(([k, v]) => `${k} ${v}`).join(", ") || "none"}</td>
    </tr>
  );

  return (
    <main>
      <header>
        <h1>Agent report workspace</h1>
        <p>
          Ask for a report and four agents build it. The second run never reads quite like the first, so nothing is
          published until checks pass, and your feedback becomes a rule the next run must meet. The sales data is
          invented; the writer is a simulated model that makes real kinds of mistakes.
        </p>
      </header>
      {error && <p className="error">{error}</p>}

      <section className="controls">
        <label>
          Goal
          <select
            value={goal}
            onChange={(e) => {
              setGoal(e.target.value);
              reset();
            }}
          >
            {goals.map((g) => (
              <option key={g.id} value={g.id}>
                {g.text}
              </option>
            ))}
          </select>
        </label>
        <label>
          Seed
          <input type="number" value={seed} onChange={(e) => setSeed(Math.trunc(Number(e.target.value)) || 0)} />
        </label>
        <button className="primary" onClick={run} disabled={running}>
          {running ? "Agents working…" : "Run agents"}
        </button>
      </section>

      <div className="columns">
        <section>
          <h2>Agent handoffs</h2>
          {!view && <p className="muted">Press Run agents to watch the work pass between them.</p>}
          <ol className="steps">
            {view?.steps.map((s, i) =>
              s.type === "agent" ? (
                <li key={i} className={`step ${s.agent}`}>
                  <strong>{s.agent}</strong> {s.message}
                </li>
              ) : (
                <li key={i} className={s.from === "checker" ? "handoff back" : "handoff"}>
                  {s.from} → {s.to}: {s.carries}
                </li>
              ),
            )}
          </ol>
        </section>

        <section>
          <h2>Report</h2>
          {view?.status && (
            <p className={`badge ${view.status}`}>
              {view.status === "published" ? "Published: every check passed" : "Held: not published, checks still fail"}
            </p>
          )}
          {view?.draft && view.table ? (
            <>
              <p className="muted">
                Draft {view.draft.attempt}, {view.draft.source} writer. Press a figure to find its cell.
              </p>
              <Artifact table={view.table} text={view.draft.text} />
              <ul className="checks">
                {view.checks?.map((c) => (
                  <li key={c.id} className={c.passed ? "ok" : "fail"}>
                    {c.passed ? "✓" : "✗"} {c.label}
                    {!c.passed && <em> ({c.detail})</em>}
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted">No report yet.</p>
          )}
        </section>
      </div>

      <section>
        <h2>Teach the workspace</h2>
        <div className="controls">
          <label>
            Feedback
            <select value={ruleId} onChange={(e) => setRuleId(e.target.value as RuleId)}>
              {Object.entries(labels).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Note (optional)
            <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} />
          </label>
          <button
            onClick={() =>
              work(
                "rule",
                () =>
                  json<Rule[]>(url("/api/rules"), {
                    method: "POST",
                    headers: { "content-type": "application/json" },
                    body: JSON.stringify({ id: ruleId, note }),
                  }),
                (next) => {
                  changeRules(next);
                  setNote("");
                },
              )
            }
          >
            Remember this
          </button>
        </div>
        {rules.length === 0 && <p className="muted">Nothing remembered yet.</p>}
        <ul className="rules">
          {rules.map((r) => (
            <li key={r.id}>
              <span>
                {labels[r.id]}
                {r.note && <em> ({r.note})</em>}
              </span>
              <button onClick={() => work("rule", () => json<Rule[]>(url(`/api/rules/${r.id}`), { method: "DELETE" }), changeRules)}>
                Forget
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>Is it repeatable?</h2>
        <button
          disabled={!!busy}
          onClick={() => work("repeat", () => json<RepeatReport>(url("/api/repeat", { goal, seed })), setRepeats)}
        >
          Run 10 times
        </button>
        {repeats && (
          <>
            <p>
              <strong>{repeats.published} of 10</strong> published, {repeats.passedFirstTry} of them on the first draft.{" "}
              {repeats.distinctWordings} different wordings.
            </p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Seed</th>
                    <th>Result</th>
                    <th>Drafts</th>
                    <th>Caught on draft 1</th>
                  </tr>
                </thead>
                <tbody>
                  {repeats.runs.map((r) => (
                    <tr key={r.seed}>
                      <th>{r.seed}</th>
                      <td className={r.status === "published" ? "ok" : "fail"}>{r.status}</td>
                      <td>{r.attempts}</td>
                      <td>{r.failedFirst.join(", ") || "nothing"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section>
        <h2>Release gate</h2>
        <p className="muted">Runs every goal on 40 seeds, once with a single draft and once with the repair loop.</p>
        <button disabled={!!busy} onClick={() => work("eval", () => json<EvalReport>(url("/api/eval")), setReport)}>
          Run eval suite
        </button>
        {report && (
          <>
            <p className={`badge ${report.verdict === "ship" ? "published" : "held"}`}>
              {report.verdict === "ship" ? "Ship" : "Hold"}: {report.reason}
            </p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Mode</th>
                    <th>Published</th>
                    <th>Failures left</th>
                  </tr>
                </thead>
                <tbody>
                  {scoreRow("Single draft", report.oneShot)}
                  {scoreRow("Repair loop", report.withRepair)}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
