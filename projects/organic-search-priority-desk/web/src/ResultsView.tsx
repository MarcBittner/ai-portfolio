import { useMemo, useState } from "react";
import { forecast } from "./core/brief";
import { VERDICT_NAME, nextData, review, shippedWork, showDate } from "./core/cycle";
import type { Result, Review } from "./core/cycle";
import { diagnose } from "./core/model";
import { exportCsv, sampleAfter, trackerCsv } from "./core/sample";
import { num, pct, plural, pos, signed } from "./core/text";
import { TYPES, TYPE_NAME } from "./core/types";
import type { Data, WorkItem } from "./core/types";
import { load } from "./state";
import type { State, Texts } from "./state";

interface Props {
  state: State; data: Data; setAfter: (a: State["after"]) => void; onList: () => void;
  onNext: (r: Review, texts: Texts, shipped: WorkItem[]) => void;
}
const move = (n: number) => (n > 0 ? "+" : "") + n + "%";

export function ResultsView({ state, data, setAfter, onList, onNext }: Props) {
  const { commitment: c, after, settings } = state;
  const [cur, setCur] = useState("");
  const [tracker, setTracker] = useState("");
  const [error, setError] = useState("");
  const judged = useMemo(() => {
    if (!c || !after) return null;
    const loaded = load({ ...state.texts, cur: after.cur, tracker: after.tracker }).data;
    const next = nextData(data, loaded.cur, loaded.tracker);
    return { next, review: review(c, diagnose(next, settings), loaded.tracker, settings.rates) };
  }, [c, after, data, settings, state.texts]);

  if (!c) {
    return (
      <section className="empty">
        <h1>Nothing is with the teams yet</h1>
        <p>Commit a plan first. Its forecasts are frozen then, so nobody can move the goal after the launch.</p>
        <button className="main" onClick={onList}>Back to the ranked list</button>
      </section>
    );
  }

  const shipped = shippedWork(c);
  const judge = () => {
    try {
      load({ ...state.texts, cur, tracker: tracker || state.texts.tracker });
      setError("");
      setAfter({ cur, tracker: tracker || state.texts.tracker });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!judged) {
    return (
      <>
        <h1>{plural(c.items.length, "line")} out. Launch by {showDate(c.dates.launch)}, measure {showDate(c.dates.from)} to {showDate(c.dates.to, true)}</h1>
        <p>These forecasts are frozen. Each one is judged against pages nobody touched, so a busy season cannot pass for good work.</p>
        <div className="scroll"><table>
          <thead><tr><th>Rank</th><th>Work</th><th>Forecast</th><th>It worked if</th></tr></thead>
          <tbody>{c.items.map((l) => (
            <tr key={l.id}><td>{l.rank}</td><td>{l.title}</td><td>{forecast(l)}</td>
              <td>{l.type === "cite" ? `cited on at least ${num(l.answers.low)} more searches` : `at least ${num(l.clicks.low)} clicks above the untouched pages`}</td></tr>
          ))}</tbody>
        </table></div>
        <section className="panel after">
          <h2>After the 28 days</h2>
          {state.sample && (
            <><p>The sample has invented exports for {showDate(c.dates.from)} to {showDate(c.dates.to, true)}. They depend on what you committed.</p>
              <button className="main" onClick={() => {
                const a = sampleAfter(data.prev, data.cur, data.tracker, shipped);
                setAfter({ cur: exportCsv(a.cur), tracker: trackerCsv(a.tracker) });
              }}>Load the sample results</button></>
          )}
          <details open={!state.sample}>
            <summary>Paste your own export for those weeks</summary>
            <label>Search Console rows, page and query together<textarea rows={6} value={cur} onChange={(e) => setCur(e.target.value)} placeholder="page,query,clicks,impressions,position" /></label>
            <label>AI answer tracker, now<textarea rows={4} value={tracker} onChange={(e) => setTracker(e.target.value)} placeholder="query,aio_before,aio_now,chatgpt,perplexity,gemini" /></label>
            {error && <p className="error" role="alert">{error}</p>}
            <button onClick={judge}>Judge the results</button>
          </details>
        </section>
      </>
    );
  }

  const r = judged.review;
  const count = (v: Result["verdict"]) => r.results.filter((x) => x.verdict === v).length;
  const misses = r.results.length - count("met") - count("unreadable");
  const fooled = r.results.filter((x) => x.measure === "clicks" && x.verdict === "none" && x.raw > x.before * 1.05);
  return (
    <>
      <p className="period">{r.label}</p>
      <h1>{count("met")} met the forecast, {misses} did not{count("unreadable") ? `, ${count("unreadable")} cannot be told` : ""}</h1>
      {fooled.map((x) => (
        <p key={x.item.id} className="lead"><b>{x.item.title}</b> looks like a win at {move(pct(x.before, x.raw))}. Pages nobody touched moved {move(pct(1, r.trends[x.section].ratio))} in the same weeks, and its position {pos(x.positionBefore) === pos(x.positionAfter) ? `stayed at ${pos(x.positionAfter)}` : `went from ${pos(x.positionBefore)} to ${pos(x.positionAfter)}`}. The work did nothing we can prove.</p>
      ))}
      <div className="scroll"><table>
        <thead><tr><th>Rank</th><th>Work</th><th>Verdict</th><th>What it looks like</th><th>Untouched pages</th><th>What the work did</th><th>Forecast</th><th>Position</th></tr></thead>
        <tbody>{r.results.map((x) => (
          <tr key={x.item.id}>
            <td>{x.item.rank}</td><td>{x.item.title}</td><td><span className={"verdict " + x.verdict}>{VERDICT_NAME[x.verdict]}</span></td>
            {x.measure === "clicks" ? (
              <><td>{x.before ? `${move(pct(x.before, x.raw))} clicks` : `${num(x.raw)} clicks from none`}</td><td>{r.trends[x.section].pages ? move(pct(1, r.trends[x.section].ratio)) : "none"}</td>
                <td>{signed(x.effect)} clicks, chance alone is ±{num(x.noise)}</td><td>{num(x.item.clicks.low)} to {num(x.item.clicks.high)}</td></>
            ) : (
              <><td>cited on {num(x.before)} to {num(x.after)} searches</td><td>same searches</td><td>{signed(x.effect)} searches cited</td><td>{num(x.item.answers.low)} to {num(x.item.answers.high)}</td></>
            )}
            <td>{pos(x.positionBefore)} to {pos(x.positionAfter)}</td>
          </tr>
        ))}</tbody>
      </table></div>
      <h2>What the desk learned</h2>
      <p>The success rate is the share of the clicks or citations on offer that this kind of work wins. It sets the next forecasts. A starting rate weighs as much as three results.</p>
      <div className="scroll"><table>
        <thead><tr><th>Kind of work</th><th>Success rate before</th><th>Now</th></tr></thead>
        <tbody>{TYPES.filter((k) => Math.abs(r.rates[k] - settings.rates[k]) > 1e-9).map((k) => (
          <tr key={k}><td>{TYPE_NAME[k]}</td><td>{Math.round(settings.rates[k] * 100)}%</td><td>{Math.round(r.rates[k] * 100)}%</td></tr>
        ))}</tbody>
      </table></div>
      <div className="buttons">
        <button className="main" onClick={() => onNext(r, { ...state.texts, cur: exportCsv(judged.next.cur), tracker: trackerCsv(judged.next.tracker) }, shipped)}>Start next month with these results</button>
        <button onClick={() => setAfter(null)}>Use another export</button>
      </div>
    </>
  );
}
