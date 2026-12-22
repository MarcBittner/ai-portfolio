import { useEffect, useState } from "react";
import type { Choices, Desk, Question } from "../../src/desk";

const START: Choices = { extraWeeks: {}, moves: {}, pinned: [], exploration: 10 };
const tone: Record<string, string> = {
  Ship: "good", Committed: "good", Stop: "bad", Drop: "bad", "Stopped by experiment": "bad",
  "Keep running": "wait", "Does not fit": "wait",
};

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data as T;
}

export function App() {
  const [desk, setDesk] = useState<Desk>();
  const [error, setError] = useState("");
  const [asked, setAsked] = useState<Record<string, Question>>({});
  const [asking, setAsking] = useState("");

  async function apply(choices: Choices) {
    try {
      setDesk(await post<Desk>("/api/desk", choices));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => { void apply(START); }, []);
  if (!desk) return <main><p>{error || "Loading the quarter..."}</p></main>;
  const c = desk.choices;
  const learned = desk.results.filter((r) => r.learned);

  return (
    <main>
      <header>
        <div>
          <h1>Wallet rewards: two squads, one quarter</h1>
          <p>Activation and retention for a self-custody wallet. All data is invented.</p>
        </div>
        <button onClick={() => { setAsked({}); void apply(START); }}>Reset</button>
      </header>
      {error && <p role="alert" className="alert">{error}</p>}

      <section className="kpis">
        {desk.forecast.map((f) => (
          <article key={f.kpi}>
            <h3>{f.kpi === "activation" ? "Activation: first swap in 7 days" : "Retention: active in week 4"}</h3>
            <strong className={f.expected >= f.target ? "good" : "wait"}>{f.expected}%</strong>
            <span>expected. Now {f.now}%, target {f.target}%</span>
          </article>
        ))}
      </section>

      <section>
        <h2>Reward experiments</h2>
        <div className="cards">
          {desk.results.map((r) => (
            <article key={r.id} aria-label={r.name}>
              <h3>{r.name} <span className={`tag ${tone[r.call]}`}>{r.call}</span></h3>
              <p>{r.hypothesis}</p>
              <p className="figures">
                {r.control.toFixed(1)}% without, {r.variant.toFixed(1)}% with the reward
                {r.costPerExtra !== null && `. $${r.costPerExtra.toFixed(2)} in rewards per extra wallet`}
              </p>
              <p className="why">{r.why}</p>
              {r.call === "Keep running" && (
                <button onClick={() => apply({ ...c, extraWeeks: { ...c.extraWeeks, [r.id]: (c.extraWeeks[r.id] ?? 0) + 1 } })}>
                  Add a week of traffic
                </button>
              )}
            </article>
          ))}
        </div>
      </section>

      <section>
        <h2>Quarter roadmap</h2>
        <label className="slider">
          Exploration time: <b>{c.exploration}%</b>
          <input type="range" min={0} max={30} step={5} value={c.exploration} aria-label="Exploration time"
            onChange={(e) => apply({ ...c, exploration: Number(e.target.value) })} />
        </label>
        {desk.squads.map((s) => (
          <div key={s.id}>
            <h3>{s.name}: {s.used} of {s.capacity} engineer-weeks, {s.engineers} engineers</h3>
            <div className="scroll">
              <table aria-label={`${s.name} roadmap`}>
                <thead><tr><th>Request</th><th>From</th><th>Moves</th><th>Weeks</th><th>Score</th><th>Status</th><th>Commit first</th></tr></thead>
                <tbody>
                  {desk.items.filter((i) => i.squad === s.id).map((i) => (
                    <tr key={i.id}>
                      <td>{i.title}<small>{i.note}</small></td>
                      <td>{i.from}</td>
                      <td>{i.kpi} +{i.lift}</td>
                      <td>{i.weeks}</td>
                      <td>{i.score}</td>
                      <td><span className={`tag ${tone[i.status]}`}>{i.status}</span></td>
                      <td>
                        <input type="checkbox" aria-label={`Commit first: ${i.title}`} checked={i.pinned}
                          disabled={i.status === "Stopped by experiment"}
                          onChange={() => apply({ ...c, pinned: i.pinned ? c.pinned.filter((p) => p !== i.id) : [...c.pinned, i.id] })} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ))}
      </section>

      <section>
        <h2>Engineers and their growth goals</h2>
        <div className="scroll">
          <table aria-label="Engineers">
            <thead><tr><th>Engineer</th><th>Squad</th><th>Wants to grow in</th><th>Next step for your 1:1</th></tr></thead>
            <tbody>
              {desk.people.map((p) => (
                <tr key={p.id}>
                  <td>{p.name}<small>{p.level}, away {p.weeksOut} {p.weeksOut === 1 ? "week" : "weeks"}</small></td>
                  <td>
                    <select aria-label={`Squad for ${p.name}`} value={p.squad}
                      onChange={(e) => apply({ ...c, moves: { ...c.moves, [p.id]: e.target.value as "activation" | "retention" } })}>
                      {desk.squads.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </select>
                  </td>
                  <td>{p.growthGoal}</td>
                  <td className={p.onPlan ? "" : "wait"}>{p.next}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>What the team learned</h2>
        <div className="cards">
          {learned.map((r) => (
            <article key={r.id} aria-label={`Lesson: ${r.name}`}>
              <h3>{r.name} <span className={`tag ${tone[r.call]}`}>{r.call}</span></h3>
              <p>{r.learned}</p>
              {(r.call === "Stop" || r.call === "Drop") && (asked[r.id] ? (
                <p><b>Ask research:</b> {asked[r.id]!.text}<small>Written by: {asked[r.id]!.source}. {asked[r.id]!.checked}.</small></p>
              ) : (
                <button disabled={asking !== ""} onClick={async () => {
                  setAsking(r.id);
                  try {
                    const q = await post<Question>(`/api/question/${r.id}`, c);
                    setAsked((all) => ({ ...all, [r.id]: q }));
                  } catch (e) { setError((e as Error).message); }
                  setAsking("");
                }}>{asking === r.id ? "Writing..." : "Draft a research question"}</button>
              ))}
            </article>
          ))}
        </div>
      </section>

      <section>
        <h2>Update for product, design and research</h2>
        <article aria-label="Stakeholder update">{desk.update.map((line) => <p key={line}>{line}</p>)}</article>
      </section>
    </main>
  );
}
