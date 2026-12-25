import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Ask, type Comparison, type Model, type Review, type Settled } from "./api";
import { Groups, Weeks } from "./charts";
import { ACTION, day, headline, money, note, percent, plainSays, times, whole, whyNotPlain } from "./text";

type Source = { id: string; csv?: string; fileName?: string };
type Knobs = { weeks: string; limit: string; window: string; check: string; miss: string; today: string; until: string };
const knobsFor = (m?: Model): Knobs => ({
  weeks: "8", limit: "25", window: String(m?.window ?? 90), check: String(m?.check_cost ?? 10),
  miss: String(m?.miss_cost ?? 100), today: "", until: "",
});
const OWN = { name: "Your file", cases: "cases", outcomes: "outcomes", segment_by: "segment", check: "check the case" };

export function App() {
  const [models, setModels] = useState<Model[]>([]);
  const [monday, setMonday] = useState("");
  const [source, setSource] = useState<Source>({ id: "disputes" });
  const [knobs, setKnobs] = useState<Knobs>(knobsFor());
  const [applied, setApplied] = useState<Knobs>(knobsFor());
  const [review, setReview] = useState<Review | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [settled, setSettled] = useState<Settled | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [paste, setPaste] = useState("");
  const [copied, setCopied] = useState(false);
  const [ownWindow, setOwnWindow] = useState("90");
  const turn = useRef(0);
  const desk = useRef<HTMLElement>(null);
  const options = useRef<HTMLElement>(null);
  const result = useRef<HTMLElement>(null);
  useEffect(() => { if (comparison) show(options.current); }, [comparison]);
  useEffect(() => { if (settled) show(result.current); }, [settled]);

  const model = models.find((m) => m.id === source.id);
  const words = source.csv === undefined && model ? model : OWN;

  const ask = useCallback((s: Source, k: Knobs): Ask => ({
    ...(s.csv === undefined ? { model: s.id } : { csv: s.csv }),
    ...(k.today && { as_of: k.today }), ...(k.until && { window_end: k.until }),
    weeks: Number(k.weeks), tolerance: Number(k.limit) / 100, window: Number(k.window),
    check_cost: Number(k.check), miss_cost: Number(k.miss),
  }), []);

  // Only the newest request may write to the screen, so quick clicks cannot leave an older answer standing.
  const run = useCallback(async (label: string, work: () => Promise<() => void>) => {
    const mine = ++turn.current;
    setBusy(label); setError("");
    try {
      const apply = await work();
      if (mine === turn.current) apply();
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, []);

  const open = useCallback((s: Source, k: Knobs, scroll = false) => run("Checking", async () => {
    const r = await call<Review>("review", ask(s, k));
    return () => {
      setSource(s); setKnobs(k); setApplied(k); setReview(r); setComparison(null); setSettled(null); setCopied(false);
      if (s.csv === undefined && s.id !== here()) window.history.pushState(null, "", `#${s.id}`);
      if (scroll) show(desk.current);
    };
  }), [ask, run]);

  const start = useCallback((id = "") => run("Loading", async () => {
    const list = await call<{ today: string; models: Model[] }>("models");
    const m = list.models.find((x) => x.id === id) ?? list.models[0];
    const k = knobsFor(m), s = { id: m.id };
    const r = await call<Review>("review", ask(s, k));
    return () => {
      setModels(list.models); setMonday(list.today); setSource(s); setKnobs(k); setApplied(k); setReview(r);
      setComparison(null); setSettled(null); setPaste(""); setCopied(false); setOwnWindow("90");
      if (here() && here() !== m.id) window.history.replaceState(null, "", window.location.pathname);
    };
  }), [ask, run]);
  useEffect(() => { void start(here()); }, [start]);
  // Back and forward move between the sample models that were opened.
  useEffect(() => {
    const back = () => { const m = models.find((x) => x.id === here()) ?? models[0]; if (m) void open({ id: m.id }, knobsFor(m)); };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [models, open]);

  const compare = () => run("Training and testing", async () => {
    const c = await call<Comparison>("compare", ask(source, applied));
    return () => { setComparison(c); setSettled(null); };
  });
  const settle = () => run("Settling", async () => {
    const s = await call<Settled>("replay", ask(source, { ...applied, check: knobs.check, miss: knobs.miss }));
    return () => setSettled(s);
  });
  const moveOn = () => review?.verdict.until &&
    open(source, { ...applied, today: review.verdict.until, until: review.window_end });
  const readFile = async (f?: File) => {
    if (!f) return;
    if (f.size > 5_500_000) return setError("The file is larger than 5.5 MB. Send a shorter period.");
    const csv = await f.text();
    void open({ id: "own", csv, fileName: f.name }, { ...knobsFor(), window: ownWindow }, true);
  };

  const field = (key: keyof Knobs, label: string, unit: string, type = "number") => (
    <label>{label}
      <span><input type={type} value={type === "date" ? knobs[key] || review?.as_of || "" : knobs[key]} min={type === "number" ? 1 : undefined}
        onChange={(e) => setKnobs({ ...knobs, [key]: e.target.value })} /> {unit}</span>
    </label>
  );
  const dirty = (["today", "weeks", "limit", "window"] as const).some((x) => knobs[x] !== applied[x]);
  const text = review ? note(words, review, comparison, settled) : "";
  const best = settled && Math.min(...settled.rows.map((r) => r.cost));

  return (
    <main>
      <header>
        <div>
          <h1>Late-label retrain desk</h1>
          <p>For data science teams whose live models are judged by outcomes that arrive weeks later. Is the drift
            alarm real, or are the labels just not in yet? Decide that before anyone retrains.</p>
          <p><b>Start here:</b> press Open on Trade disputes, then Train and compare 5 options.</p>
        </div>
      </header>

      <section>
        <h2>{monday ? `Four invented live models on Monday, ${day(monday)}` : busy ? "Loading the four sample models" : "The sample models did not load"}</h2>
        {!monday && !busy && <button className="main" onClick={() => void start(here())}>Load them again</button>}
        <div className="scroll" hidden={!monday}>
          <table className="models">
            <thead><tr><th>Model</th><th>Plain monitor <span>seen ÷ predicted</span></th>
              <th>This desk <span>seen ÷ due by today</span></th><th /></tr></thead>
            <tbody>
              {models.map((m) => (
                <tr key={m.id} className={m.id === source.id ? "current" : ""}>
                  <td><b>{m.name}</b><span>{m.team}</span></td>
                  <td><b className={m.plain.alarm ? "alarm" : ""}>{m.plain.alarm ? "▲ " : ""}{plainSays(m.plain)}</b><span>{times(m.plain.ratio)}</span></td>
                  <td><b>{ACTION[m.verdict.action]}</b><span>{times(m.corrected)}{m.verdict.action === "wait" && ", not to be trusted yet"}</span></td>
                  <td><button aria-label={`Open ${m.name}`} onClick={() => void open({ id: m.id }, knobsFor(m), true)}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {error && <div className="error" role="alert"><span>{error}</span><button onClick={() => setError("")}>Close</button></div>}
      {busy && <p className="busy" role="status">{busy}…</p>}

      {review && (
        <section ref={desk} className="desk">
          <div className={`verdict ${review.verdict.action}`}>
            <p className="eyebrow">{words.name}{source.fileName ? `: ${source.fileName}` : ""}, as of {day(review.as_of)}. Under review: {words.cases} from {day(review.window_start)} to {day(review.window_end)}</p>
            <h2>{headline(review)}</h2>
            {!review.finished_only && <p>{whyNotPlain(review, words.outcomes)}</p>}
            <p>{review.verdict.why}</p>
            <div className="facts">
              <div><b>{whole(review.overall.expected_total)}</b>{words.outcomes} predicted</div>
              <div><b>{whole(review.overall.expected_now)}</b>{review.finished_only ? "due by today: every case has had its full time" : `due by today: ${percent(review.overall.filed_part)} are usually in by now`}</div>
              <div><b>{whole(review.overall.seen)}</b>seen by today</div>
              <div><b>{times(review.overall.ratio)}</b>seen ÷ due, 95% interval {review.overall.low.toFixed(2)} to {review.overall.high.toFixed(2)}</div>
            </div>
            <div className="row">
              {review.verdict.until && review.verdict.until > review.as_of && source.csv === undefined &&
                <button className="main" disabled={!!busy} onClick={() => void moveOn()}>Move today to {day(review.verdict.until)}</button>}
              <button className={review.verdict.action === "wait" ? "" : "main"} disabled={!!busy} onClick={() => void compare()}>Train and compare 5 options</button>
            </div>
            {review.notes.map((n) => <p key={n} className="hint">{n}</p>)}
          </div>

          <div className="two">
            <div>
              <Weeks weeks={review.weeks} outcomes={words.outcomes} cases={words.cases} />
              <h3>Has the filing speed changed?</h3>
              <p>
                {review.finished_only
                  ? "It no longer matters: every case under review has had its full time."
                  : <>Of the {words.outcomes} filed within {review.speed.by_day} days, the share in by day {review.speed.half_day} was{" "}
                    <b>{early(review.speed.before)}</b> before and <b>{early(review.speed.recent)}</b> in the period under review.{" "}
                    {review.speed.changed ? <b className="alarm">▲ Changed. The estimate above cannot be trusted yet.</b> : "No clear change, so the past speed is used."}</>}
              </p>
            </div>
            <div>
              <h3 className="first">Where the model is off</h3>
              <Groups rows={review.groups} tolerance={review.tolerance} segmentBy={words.segment_by} />
            </div>
          </div>

          <form className="knobs" onSubmit={(e) => { e.preventDefault(); void open(source, knobs); }}>
            {field("today", "Today is", "", "date")}
            {field("weeks", "Weeks under review", "weeks")}
            {field("limit", "Error you accept", "%")}
            {source.csv !== undefined && field("window", "An outcome can take", "days")}
            <button className={dirty ? "main" : ""} disabled={!!busy}>Check again</button>
            {dirty && <span className="hint">Changed. The answers here still use the old values.</span>}
          </form>
        </section>
      )}

      {comparison && review && (
        <section ref={options}>
          <h2>{comparison.pick === null ? "Nothing is released" : `Choice: ${comparison.rows.find((r) => r.id === comparison.pick)!.name}`}</h2>
          <p>{comparison.note}</p>
          <p className="hint">Each case was scored by a copy trained without it, in {comparison.folds} rounds.</p>
          <div className="scroll">
            <table className="options">
              <thead><tr><th>Option</th><th className="n">Error on labels as they stand</th><th className="n">Error corrected for late filing</th>
                {comparison.rows[0].groups.map((g) => <th className="n" key={g.name}>{g.name} <span>seen ÷ due</span></th>)}</tr></thead>
              <tbody>
                {comparison.rows.map((r) => (
                  <tr key={r.id} className={r.id === comparison.pick ? "current" : ""}>
                    <td>{r.name}{r.id === comparison.pick && <b className="tag">chosen</b>}</td>
                    <td className="n" data-label="Error on labels as they stand">{r.loss_plain.toFixed(4)}{r.loss_plain === Math.min(...comparison.rows.map((x) => x.loss_plain)) && <b className="tag trap">looks best today</b>}</td>
                    <td className="n" data-label="Error corrected for late filing">{r.loss_corrected.toFixed(4)}{r.loss_corrected === Math.min(...comparison.rows.map((x) => x.loss_corrected)) && <b className="tag">lowest</b>}</td>
                    {r.groups.map((g) => <td key={g.name} className="n" data-label={`${g.name}, seen ÷ due`}>{r.fails.includes(g.name) ? <b className="alarm">▲ {times(g.ratio)}</b> : times(g.ratio)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">Error is log loss, lower is better. ▲ marks a segment outside your {percent(review.tolerance)} limit by more than luck allows.</p>
          <form className="knobs" onSubmit={(e) => { e.preventDefault(); void settle(); }}>
            {field("check", `Cost to ${words.check}`, "$")}
            {field("miss", `Cost of one missed ${words.outcomes === "outcomes" ? "outcome" : "case"}`, "$")}
            <button className="main" disabled={!!busy}>Show what really happened next</button>
          </form>
        </section>
      )}

      {settled && comparison && (
        <section ref={result}>
          <h2>What happened next: {whole(settled.actual)} {words.outcomes}</h2>
          <p>{source.csv === undefined && "The invented data runs on past today, so the answer is known. "}The {whole(settled.cases)} {words.cases} from {day(settled.start)} to {day(settled.end)}, scored by each option as it
            was trained. Their {words.outcomes} were final on {day(settled.final_on)}, and none was used in training.
            A case is checked when its risk is above {percent(settled.check_above)}, the point where a check pays.</p>
          <div className="scroll">
            <table className="options">
              <thead><tr><th>Option</th><th className="n">Predicted</th><th className="n">Checked</th><th className="n">Missed</th><th className="n">Total cost</th></tr></thead>
              <tbody>
                {settled.rows.map((r) => (
                  <tr key={r.id} className={r.id === comparison.pick ? "current" : ""}>
                    <td>{r.name}{r.id === comparison.pick && <b className="tag">chosen</b>}</td>
                    <td className="n" data-label="Predicted">{whole(r.predicted)}</td><td className="n" data-label="Checked">{whole(r.checked)}</td><td className="n" data-label="Missed">{r.missed}</td>
                    <td className="n" data-label="Total cost">{money(r.cost)}{r.cost === best && <b className="tag">cheapest</b>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {review && (
        <section>
          <h2>Note for the business owner</h2>
          <pre>{text}</pre>
          <button onClick={() => navigator.clipboard?.writeText(text).then(() => setCopied(true), () => setCopied(false))}>{copied ? "Copied" : "Copy note"}</button>
        </section>
      )}

      <section>
        <h2>Check your own model</h2>
        <p>One line per scored case, with the columns <code>case_date</code>, <code>score</code> (0 to 1) and <code>outcome_date</code>
          {" "}(empty if nothing was filed). Optional: <code>segment</code>, and numbers in columns that start with <code>x_</code> for the retrain.
          The file is read, answered and not kept.</p>
        <div className="knobs">
          <label>An outcome can take
            <span><input type="number" min={1} value={ownWindow} onChange={(e) => setOwnWindow(e.target.value)} /> days</span></label>
          <label>File <input type="file" accept=".csv,text/csv" onChange={(e) => { void readFile(e.target.files?.[0]); e.target.value = ""; }} /></label>
          <a href="/api/sample-file/disputes">Download the Trade disputes sample</a>
        </div>
        <textarea aria-label="Or paste the lines here" placeholder={"Or paste the lines here:\ncase_date,score,outcome_date,segment"} value={paste} onChange={(e) => setPaste(e.target.value)} rows={4} />
        <button disabled={!!busy} onClick={() => void open({ id: "own", csv: paste, fileName: "pasted lines" }, { ...knobsFor(), window: ownWindow }, true)}>Check pasted lines</button>
      </section>
      <footer>
        <p>All businesses and sample cases here are invented. No language model is used: the numbers and sentences come from fixed code.</p>
        <button onClick={() => void start()}>Start over with the sample data</button>
      </footer>
    </main>
  );
}

const here = () => window.location.hash.slice(1);
/** A result that appears below the button must come into view, or the press seems to do nothing. */
const show = (e: HTMLElement | null) => e?.scrollIntoView({
  behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
const early = (g: { outcomes: number; early: number }) => (g.outcomes ? `${percent(g.early / g.outcomes)} (${g.early} of ${g.outcomes})` : "unknown");
