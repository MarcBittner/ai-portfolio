import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Info, type Range, type Review, type Run, type Settings, type Trial } from "./api";
import { OwnLog } from "./OwnLog";
import { ANSWER, change, freshText, headline, pct, reason, scale, sizeText, span, swapText, trialText, whole, winners } from "./view";

const START: Settings = { beside: false, depth: 100, days: 28, smallest: 0.03, harm: 0.02, cap: null };

export function RangeBar({ range, at, smallest, harm, answer }: {
  range: Range; at: (x: number) => number; smallest: number; harm: number; answer: string;
}) {
  return (
    <span className={`range ${answer}`} role="img" aria-label={`${change(range.value)}, from ${span(range)}`}
      title={`${change(range.value)}, 95% range ${span(range)}. Dashed: loss accepted ${change(-harm)} and smallest lift ${change(smallest)}.`}>
      <i className="limit" style={{ left: `${at(-harm)}%` }} /><i className="zero" style={{ left: `${at(0)}%` }} />
      <i className="limit" style={{ left: `${at(smallest)}%` }} />
      <i className="line" style={{ left: `${at(range.low)}%`, width: `${at(range.high) - at(range.low)}%` }} />
      <i className="dot" style={{ left: `${at(range.value)}%` }} />
    </span>
  );
}

export function Answer({ answer }: { answer: keyof typeof ANSWER }) {
  return <span className={`answer ${answer}`}><b aria-hidden>{ANSWER[answer].mark}</b> {ANSWER[answer].label}</span>;
}

export function PercentField({ label, value, min, max, set }: {
  label: string; value: number; min: number; max: number; set: (x: number) => void;
}) {
  const shown = String(Number((value * 100).toFixed(2)));
  const [text, setText] = useState(shown);
  useEffect(() => { if (Number(text) !== Number(shown)) setText(shown); }, [shown]);
  const n = Number(text), bad = text.trim() === "" || !(n >= min && n <= max);
  return (
    <label>{label}
      <span className="unit"><input type="number" inputMode="decimal" min={min} max={max} step="0.5" value={text} aria-invalid={bad}
        onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() && v >= min && v <= max) set(v / 100); }} />%</span>
      {bad && <small className="bad">{min} to {max}. Still using {shown}%.</small>}
    </label>
  );
}

function Detail({ run, review, info, s }: { run: Run; review: Review; info: Info; s: Settings }) {
  const [trial, setTrial] = useState<Trial | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const seed = useRef(Math.floor(Math.random() * 900_000));
  const start = async () => {
    setBusy(true); setError("");
    try {
      seed.current += 1;
      setTrial(await call<Trial>("/api/abtest", { run: run.key, beside: s.beside, depth: s.depth, smallest: s.smallest, seed: seed.current }));
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const share = (x: number | null) => (x === null ? "no saves" : pct(x));
  return (
    <section className="panel" id="detail" aria-label={`${run.name} in detail`}>
      <h2>{run.name}: <Answer answer={run.verdict.answer} /></h2>
      <p>{reason(run.verdict, run.lift, s.days, s.smallest, s.harm)}</p>
      <p>{swapText(run, info.slots, review.production.corrected.value)}</p>
      <h3>Where it gains and loses</h3>
      <div className="scroll"><table className="slices">
        <thead><tr><th>Slice</th><th className="n">Saves in the log</th><th className="n">Found by production</th><th className="n">Found with {run.name}</th>
          <th className="n">Saves per 100 sessions now</th><th className="n">With {run.name}</th></tr></thead>
        <tbody>{run.slices.map((x) => (
          <tr key={x.name}><td>{x.name}</td><td className="n" data-label="Saves in the log">{whole(x.rows)}</td><td className="n" data-label="Found by production">{share(x.found_now)}</td><td className="n" data-label={`Found with ${run.name}`}>{share(x.found)}</td>
            <td className="n" data-label="Saves per 100 sessions now">{x.saves_now.toFixed(1)}</td><td className="n" data-label={`With ${run.name}`}>{x.saves.toFixed(1)}</td></tr>))}</tbody>
      </table></div>
      <p className="note">Found: corrected recall@{s.depth}. A slice with few saves in the log gives a rough number.</p>
      {freshText(run) && <p>{freshText(run)}</p>}
      <h3>Settle it with a simulated A/B test</h3>
      <button className="main" onClick={start} disabled={busy}>{busy ? "Running…" : trial ? "Run the A/B test again" : run.verdict.answer === "test" ? "Run the A/B test" : "Run the A/B test anyway"}</button>
      <p className="note under">Two weeks, drawn from the true taste of the invented people. The models and the readings above never use it.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {trial && <div className="trial" role="status">
        <p><strong>{change(trial.lift.value)} saves per session</strong> ({span(trial.lift)}): {trial.control.toFixed(3)} with production, {trial.variant.toFixed(3)} with {run.name}.</p>
        <p>{trialText(trial, run.lift)} A test without end would find {change(trial.endless)}.</p>
        <p className="note">{sizeText(trial)} It ran {trial.days} days, one session a day. Draw {trial.seed}. Logged recall said {pct(run.logged.value)} against {pct(review.production.logged.value)} for production.</p>
      </div>}
    </section>
  );
}

export function App() {
  const [s, setS] = useState<Settings>(START);
  const [info, setInfo] = useState<Info | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [shown, setShown] = useState<Settings>(START);
  const [open, setOpen] = useState("b");
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const set = useCallback((x: Partial<Settings>) => setS((old) => ({ ...old, ...x })), []);

  useEffect(() => {
    const stop = new AbortController();
    const wait = setTimeout(async () => {
      try {
        const [i, r] = await Promise.all([info ?? call<Info>("/api/info", undefined, stop.signal), call<Review>("/api/review", s, stop.signal)]);
        setInfo(i); setReview(r); setShown(s); setError("");
      } catch (e) { if (!stop.signal.aborted) setError((e as Error).message); }
    }, 120);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [s, round]);

  const choose = (key: string) => {
    setOpen(key);
    requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  };
  const reset = () => { setS({ ...START }); setOpen("b"); setRound((n) => n + 1); };
  const run = review?.runs.find((x) => x.key === open);
  const top = review && winners(review);
  const working = !!review && !error && s !== shown;
  const at = review ? scale(review.runs.map((x) => x.lift), [shown.smallest, -shown.harm]) : () => 0;

  return (
    <main>
      <header>
        <div><h1>Retriever A/B test gate</h1>
          <p>For the team that owns candidate retrieval. Four new retrievers, one free A/B slot. Offline recall is measured on a log that production filled itself, so it favours production. This page corrects for that, replays each run through the ranker and names the run to test.</p>
          <p><strong>Press a run in the table</strong> to see why, then run its A/B test. People, posts and saves are invented.</p></div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error} {review && "The numbers below belong to the settings before. "}<button onClick={() => setRound((n) => n + 1)}>Try again</button></p>}
      {!review || !info || !top ? !error && <p className="note">Reading the log…</p> : <>
        <section className="call" aria-live="polite" aria-busy={working}><h2>{working ? "Working out the new settings…" : headline(review).title}</h2><p>{working ? "The numbers below still belong to the settings before." : headline(review).why}</p></section>

        <section className="panel" aria-label="Settings and runs">
          <div className="settings">
            <fieldset><legend>In the test, the new retriever</legend>
              <button aria-pressed={!s.beside} onClick={() => set({ beside: false })}>Replaces production</button>
              <button aria-pressed={s.beside} onClick={() => set({ beside: true })}>Works beside production</button></fieldset>
            <label>Candidates for the ranker<select value={s.depth} onChange={(e) => set({ depth: Number(e.target.value) })}>
              {[50, 100, 200].map((k) => <option key={k}>{k}</option>)}</select></label>
            <label>Days of log<select value={s.days} onChange={(e) => set({ days: Number(e.target.value) })}>
              {[3, 7, 14, 21, 28].map((k) => <option key={k}>{k}</option>)}</select></label>
            <PercentField key={`lift${round}`} label="Smallest lift worth shipping" value={s.smallest} min={0.5} max={50} set={(smallest) => set({ smallest })} />
            <PercentField key={`loss${round}`} label="Loss you accept in the test" value={s.harm} min={0} max={50} set={(harm) => set({ harm })} />
          </div>
          <div className="scroll"><table className="runs">
            <thead><tr><th>Retriever</th><th className="n">Logged recall@{shown.depth}</th><th className="n">Corrected recall@{shown.depth}</th>
              <th>Saves per session, replayed</th><th>Verdict</th></tr></thead>
            <tbody>
              <tr><td><strong>Production</strong><small>Popular posts, bonus for followed topics</small></td>
                <td className="n">{pct(review.production.logged.value)}{top.logged === "production" && <em>highest</em>}</td>
                <td className="n">{pct(review.production.corrected.value, 1)}{top.corrected === "production" && <em>highest</em>}</td>
                <td>{review.production.saves.toFixed(2)} saves in {info.slots} slots</td><td>Serves today</td></tr>
              {review.runs.map((x) => (
                <tr key={x.key} className={open === x.key ? "open" : ""}>
                  <td><button className="link" aria-pressed={open === x.key} onClick={() => choose(x.key)}>{x.name}</button><small>{x.title}</small></td>
                  <td className="n">{pct(x.logged.value)}{top.logged === x.key && <em>highest</em>}</td>
                  <td className="n">{pct(x.corrected.value, 1)}{top.corrected === x.key && <em>highest</em>}</td>
                  <td><div className="lift"><strong>{change(x.lift.value)}</strong><RangeBar range={x.lift} at={at} smallest={shown.smallest} harm={shown.harm} answer={x.verdict.answer} /></div><small>{span(x.lift)}</small></td>
                  <td><Answer answer={x.verdict.answer} />{review.pick === x.key && <small><strong>gets the slot</strong></small>}
                    {x.verdict.days_needed && <small>needs {x.verdict.days_needed} days of log</small>}</td>
                </tr>))}
            </tbody>
          </table></div>
          <p className="note">Bars show the 95% range on one scale. Solid line: no change. Dashed lines: your two limits. Several runs can be ready. The slot goes to the one with the best low end.</p>
        </section>

        {run && <Detail key={[run.key, shown.beside, shown.depth, shown.smallest, round].join()} run={run} review={review} info={info} s={shown} />}

        <OwnLog smallest={s.smallest} harm={s.harm} cap={s.cap} />

        <details className="panel"><summary>How the numbers are made</summary>
          <p><strong>Logged recall</strong> is the share of saved posts that the retriever has among its candidates. Every saved post was first shown by production, so this rewards copying production.</p>
          <p><strong>Corrected recall</strong> gives each save the weight 1 ÷ the chance that it was shown. A save on a post that had a 1 in 50 chance to be shown stands for 50 saves. {pct(info.explore)} of the slots were drawn evenly from all {whole(info.posts)} posts, so every post had some chance.</p>
          <p><strong>Saves per session, replayed</strong> sends the candidates through the ranker and counts, with the same weights, only the saves on posts that would get one of the {info.slots} slots. The range is worked out per person.</p>
          <p><strong>This log:</strong> {whole(review.log.rows)} saves from {whole(review.log.sessions)} sessions. Only {whole(review.log.even_rows)} of them come from posts that production would hardly show, and they carry {pct(review.log.even_weight)} of the weight. The log is as steady as {whole(review.log.effective)} equal saves.</p>
          <p><strong>Is the range honest?</strong> On {info.coverage.logs} new logs drawn from the same feed, the 95% range held the true lift in {info.coverage.held} of {info.coverage.readings} readings ({pct(info.coverage.held / info.coverage.readings)}), so it is a little too narrow. Measured by <code>train/coverage.py</code> at 100 candidates, 28 days and no cap, for both ways to run the test.</p>
          <label>Largest weight one save may have<select value={s.cap ?? ""} onChange={(e) => set({ cap: e.target.value ? Number(e.target.value) : null })}>
            <option value="">No cap</option><option value="1000">1,000</option><option value="200">200</option><option value="50">50</option></select></label>
          <p className="note">A cap makes the range narrower, but it pulls the result back towards what production likes to show.</p>
          <p><strong>The models:</strong> trained with PyTorch {info.torch} on {whole(info.train_saves)} saves from the {info.train_days} days before this log. {review.runs.map((x) => `${x.name}: ${x.epochs} epochs, loss ${x.first_loss.toFixed(2)} to ${x.last_loss.toFixed(2)}`).join(". ")}.</p>
        </details>
      </>}
    </main>
  );
}
