import { useEffect, useState } from "react";
import { api } from "./api";
import Composition from "./Composition";
import type { FullRun, Meta, Outreach, Run } from "./types";
import { pct, shift, warning } from "./view";

export default function App() {
  const [meta, setMeta] = useState<Meta>();
  const [picked, setPicked] = useState<string[]>(["age_group", "gender", "region", "education"]);
  const [cap, setCap] = useState("5");
  const [question, setQuestion] = useState("heard");
  const [run, setRun] = useState<FullRun>();
  const [runs, setRuns] = useState<Run[]>([]);
  const [outreach, setOutreach] = useState<Outreach>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const fail = (e: Error) => setError(e.message);
  const history = () => api<Run[]>("/api/runs").then(setRuns);

  async function weigh() {
    setBusy(true);
    setError("");
    try {
      setRun(await api<FullRun>("/api/runs", { variables: picked, cap: Number(cap) }));
      await history();
    } catch (e) {
      fail(e as Error);
    }
    setBusy(false);
  }

  useEffect(() => {
    api<Meta>("/api/meta").then(setMeta).catch(fail);
    api<Run[]>("/api/runs")
      .then((list) => (list.length ? api<FullRun>(`/api/runs/${list[0].id}`).then(setRun).then(history) : weigh()))
      .catch(fail);
  }, []);

  useEffect(() => {
    if (run) api<Outreach>(`/api/runs/${run.id}/outreach?question=${question}`).then(setOutreach).catch(fail);
  }, [run?.id, question]);

  useEffect(() => {
    if (!run) return;
    setPicked(run.variables);
    setCap(String(run.cap));
  }, [run?.id]);

  const name = (key: string) => meta?.variables.find((v) => v.key === key)?.label ?? key;

  return (
    <main>
      <header>
        <h1>Survey weighting desk</h1>
        <p>
          A state agency asked 1,200 adults about a benefit program. Older people and graduates answered more often than
          others, so the raw totals mislead. Weight the sample to the population, then see where outreach should go next.
          All data is invented.
        </p>
      </header>

      <section className="controls">
        <fieldset>
          <legend>Weight by</legend>
          {meta?.variables.map((v) => (
            <label key={v.key}>
              <input
                type="checkbox"
                checked={picked.includes(v.key)}
                onChange={(e) => setPicked(e.target.checked ? [...picked, v.key] : picked.filter((k) => k !== v.key))}
              />
              {v.label}
            </label>
          ))}
        </fieldset>
        <label>
          Weight cap
          <input type="number" min="1" max="20" step="0.1" value={cap} onChange={(e) => setCap(e.target.value)} />
        </label>
        <button onClick={weigh} disabled={busy}>Run weighting</button>
        {error && <p role="alert" className="warn">{error}</p>}
      </section>

      {run && (
        <>
          <section className="cards">
            {run.results.map((r) => (
              <article key={r.key}>
                <h2>{r.question}</h2>
                <strong>{pct(r.weighted)}</strong>
                <span>yes, ± {pct(r.margin)}</span>
                <p>Raw total {pct(r.unweighted)}. Weighting moves it {shift(r.unweighted, r.weighted)}.</p>
              </article>
            ))}
            <article>
              <h2>Cost of weighting, run {run.id}</h2>
              <strong>{Math.round(run.effective_n)}</strong>
              <span>effective sample of {run.n}</span>
              <p>Design effect {run.design_effect.toFixed(2)}. Weights {run.min_weight.toFixed(2)} to {run.max_weight.toFixed(2)}.</p>
            </article>
          </section>
          {warning(run.max_gap) && <p className="warn">{warning(run.max_gap)}</p>}

          <section>
            <h2>Who answered</h2>
            <p className="legend">
              <i className="sample" /> raw sample <i className="weighted" /> weighted <i className="target" /> population
            </p>
            <Composition rows={run.composition} />
          </section>

          <section>
            <h2>Where to reach out next</h2>
            <label>
              Question
              <select value={question} onChange={(e) => setQuestion(e.target.value)}>
                {meta?.questions.map((q) => <option key={q.key} value={q.key}>{q.text}</option>)}
              </select>
            </label>
            <p>Groups with the largest share of the population answering no come first.</p>
            <div className="scroll">
              <table>
                <thead>
                  <tr><th>Region</th><th>Age</th><th>Responses</th><th>Yes, weighted</th><th>Estimated share of all adults answering no</th></tr>
                </thead>
                <tbody>
                  {outreach?.rows.slice(0, 8).map((r) => (
                    <tr key={r.region + r.age_group}>
                      <td>{r.region}</td>
                      <td>{r.age_group}</td>
                      <td>{r.respondents}{r.respondents < 30 && " (few)"}</td>
                      <td>{pct(r.share_yes)}</td>
                      <td>{pct((1 - r.share_yes) * r.population_share)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details>
              <summary>SQL behind this table</summary>
              <pre>{outreach?.sql}</pre>
            </details>
          </section>

          <section>
            <h2>Project file</h2>
            <p>Every run is saved with a method note written from its own numbers.</p>
            <a className="button" href={`/api/runs/${run.id}/note.md`}>Download method note</a>
            <div className="scroll">
              <table>
                <thead>
                  <tr><th>Run</th><th>Weighted by</th><th>Cap</th><th>Effective sample</th><th></th></tr>
                </thead>
                <tbody>
                  {runs.map((r) => (
                    <tr key={r.id} className={r.id === run.id ? "current" : ""}>
                      <td>{r.id}</td>
                      <td>{r.variables.map(name).join(", ") || "Nothing"}</td>
                      <td>{r.cap}</td>
                      <td>{Math.round(r.effective_n)}</td>
                      <td><button onClick={() => api<FullRun>(`/api/runs/${r.id}`).then(setRun).catch(fail)}>Open</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </main>
  );
}
