import { useEffect, useState } from "react";

type Metrics = { cycleDays: number; predictability: number; changeFailureRate: number; escapedRate: number };
type Forecast = {
  id: string; name: string; line: string; value: string; dueWeek: number; dueLabel: string;
  finishWeek: number; slackWeeks: number; status: "on track" | "at risk" | "will miss";
};
type Budget = { employees: number; partners: number; total: number; limit: number };
type Decision = { milestone: string; cut: string[]; borrow: number; from: string | null; partners: number };
type State = {
  lines: { id: string; name: string; users: string; now: Metrics; yearAgo: Metrics; trend: Metrics[] }[];
  scope: { id: string; line: string; scope: { id: string; name: string; points: number; mvp: boolean }[] }[];
  lineNames: { id: string; name: string }[];
  milestones: Forecast[];
  budget: Budget;
  decisions: Decision[];
  update: string;
  ai: { team: string; line: string; aiShare: number; aiCycleDays: number; otherCycleDays: number; aiFailure: number; otherFailure: number; coaching: string; flag: boolean }[];
};
type Preview = { after: { milestones: Forecast[]; budget: Budget }; before: { milestones: Forecast[] }; moved: Forecast[] };

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error);
  return json as T;
}

const pct = (n: number) => `${(n * 100).toFixed(0)}%`;
const money = (n: number) => `$${(n / 1_000_000).toFixed(2)}M`;
const blank = (milestone: string): Decision => ({ milestone, cut: [], borrow: 0, from: null, partners: 0 });
const when = (f: Forecast) =>
  f.slackWeeks < 0 ? `${-f.slackWeeks} wk late` : f.slackWeeks === 0 ? "no slack" : `${f.slackWeeks} wk early`;

const measures: { key: keyof Metrics; label: string; show: (n: number) => string; lowerIsBetter: boolean }[] = [
  { key: "cycleDays", label: "Cycle time", show: (n) => `${n.toFixed(1)} days`, lowerIsBetter: true },
  { key: "predictability", label: "Predictability", show: pct, lowerIsBetter: false },
  { key: "changeFailureRate", label: "Change failure rate", show: pct, lowerIsBetter: true },
  { key: "escapedRate", label: "Escaped defects", show: pct, lowerIsBetter: true },
];

const Badge = ({ status }: { status: Forecast["status"] }) => <span className={`badge ${status.replace(" ", "-")}`}>{status}</span>;

export function App() {
  const [state, setState] = useState<State>();
  const [draft, setDraft] = useState<Decision>(blank("winter-screener"));
  const [preview, setPreview] = useState<Preview>();
  const [error, setError] = useState("");

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));

  useEffect(() => {
    api<State>("/api/state").then(setState, fail);
  }, []);

  useEffect(() => {
    if (!state) return;
    let stale = false;
    api<Preview>("/api/preview", draft).then(
      (p) => { if (!stale) { setPreview(p); setError(""); } },
      (e) => { if (!stale) { setPreview(undefined); fail(e); } },
    );
    return () => { stale = true; };
  }, [draft, state]);

  if (!state) return <main><p>{error || "Loading the portfolio..."}</p></main>;

  const milestone = state.scope.find((m) => m.id === draft.milestone)!;
  const shown = preview?.after.milestones.find((m) => m.id === draft.milestone);
  const current = state.milestones.find((m) => m.id === draft.milestone)!;
  const late = state.milestones.filter((m) => m.status !== "on track");
  const choose = (id: string) => setDraft(state.decisions.find((d) => d.milestone === id) ?? blank(id));
  const save = () => api<State>("/api/decisions", draft).then(setState, fail);
  const reset = () =>
    api<State>("/api/reset", {}).then((s) => { setState(s); setDraft(blank("winter-screener")); }, fail);

  return (
    <main>
      <header>
        <div>
          <h1>Will our product lines make their school dates?</h1>
          <p>
            {late.length
              ? `${late.length} of ${state.milestones.length} milestones are late or have no slack. Spend this quarter: ${money(state.budget.total)} of ${money(state.budget.limit)}.`
              : `All ${state.milestones.length} milestones are on track. Spend this quarter: ${money(state.budget.total)} of ${money(state.budget.limit)}.`}
            {" "}All data is invented.
          </p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <section>
        <h2>Milestones</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Milestone</th><th>Product line</th><th>Needed by</th><th>Forecast</th><th>Status</th></tr></thead>
            <tbody>
              {state.milestones.map((m) => (
                <tr key={m.id} className={m.id === draft.milestone ? "selected" : ""}>
                  <td><button className="link" onClick={() => choose(m.id)}>{m.name}</button><small>{m.value}</small></td>
                  <td>{m.line}</td>
                  <td>week {m.dueWeek}<small>{m.dueLabel}</small></td>
                  <td>week {m.finishWeek}<small>{when(m)}</small></td>
                  <td><Badge status={m.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="trade">
        <h2>Trade-off: {current.name}</h2>
        <div className="columns">
          <fieldset>
            <legend>Scope (untick to defer)</legend>
            {milestone.scope.map((s) => (
              <label key={s.id} className="check">
                <input
                  type="checkbox"
                  disabled={s.mvp}
                  checked={!draft.cut.includes(s.id)}
                  onChange={(e) =>
                    setDraft({ ...draft, cut: e.target.checked ? draft.cut.filter((c) => c !== s.id) : [...draft.cut, s.id] })
                  }
                />
                <span>{s.name}{s.mvp && <em> (minimum release)</em>}</span>
              </label>
            ))}
          </fieldset>
          <fieldset>
            <legend>People</legend>
            <label>Borrow engineers
              <select value={draft.borrow} onChange={(e) => {
                const borrow = Number(e.target.value);
                const from = draft.from ?? state.lineNames.find((l) => l.id !== milestone.line)!.id;
                setDraft({ ...draft, borrow, from: borrow ? from : null });
              }}>
                {[0, 1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
            <label>Borrow from
              <select value={draft.from ?? ""} disabled={!draft.borrow} onChange={(e) => setDraft({ ...draft, from: e.target.value })}>
                {!draft.borrow && <option value="">none</option>}
                {state.lineNames.filter((l) => l.id !== milestone.line).map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            </label>
            <label>Add partner engineers
              <select value={draft.partners} onChange={(e) => setDraft({ ...draft, partners: Number(e.target.value) })}>
                {[0, 1, 2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
          </fieldset>
          <div className="result" aria-live="polite">
            {shown && preview ? (
              <>
                <p className="big">Week {shown.finishWeek} <Badge status={shown.status} /></p>
                <p>Needed by week {shown.dueWeek}, {when(shown)}.</p>
                <p>Quarter spend: {money(preview.after.budget.total)} of {money(preview.after.budget.limit)}.</p>
                {preview.moved.filter((m) => m.id !== shown.id).map((m) => (
                  <p key={m.id} className="warn">
                    Side effect: {m.name} moves from week {preview.before.milestones.find((b) => b.id === m.id)!.finishWeek} to week {m.finishWeek} ({m.status}).
                  </p>
                ))}
                <button className="primary" onClick={save}>Save decision</button>
              </>
            ) : <p className="warn">{error || "Calculating..."}</p>}
          </div>
        </div>
      </section>

      <section>
        <h2>Delivery and quality, last quarter against a year ago</h2>
        <div className="cards">
          {state.lines.map((l) => (
            <article key={l.id}>
              <h3>{l.name}</h3>
              <small>{l.users}</small>
              <dl>
                {measures.map((x) => {
                  const now = l.now[x.key];
                  const then = l.yearAgo[x.key];
                  const better = x.lowerIsBetter ? now < then : now > then;
                  return (
                    <div key={x.key}>
                      <dt>{x.label}</dt>
                      <dd>
                        <strong>{x.show(now)}</strong>
                        <span className={now === then ? "" : better ? "good" : "bad"}>was {x.show(then)}</span>
                      </dd>
                    </div>
                  );
                })}
              </dl>
            </article>
          ))}
        </div>
      </section>

      <section>
        <h2>AI-assisted development by team, last two quarters</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Team</th><th>AI-assisted changes</th><th>Cycle time, AI / other</th><th>Failure rate, AI / other</th><th>Coaching note</th></tr></thead>
            <tbody>
              {state.ai.map((t) => (
                <tr key={t.team} className={t.flag ? "flag" : ""}>
                  <td>{t.team}<small>{t.line}</small></td>
                  <td>{pct(t.aiShare)}</td>
                  <td>{t.aiCycleDays} / {t.otherCycleDays} days</td>
                  <td>{pct(t.aiFailure)} / {pct(t.otherFailure)}</td>
                  <td>{t.coaching}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Executive update</h2>
        <pre>{state.update}</pre>
      </section>
    </main>
  );
}
