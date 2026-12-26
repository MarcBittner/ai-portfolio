import { useCallback, useEffect, useRef, useState } from "react";
import { call, saying, type Base, type Given, type Program, type Review } from "./api";
import Files from "./Files";
import Mistakes from "./Mistakes";
import OwnTable from "./OwnTable";
import { many, number, reviewNote, time } from "./words";

const KEY = "would-your-data-tests-notice";
const START: Given = { files: {}, tolerance: 1, hours: 2 };

function stored(): Given {
  try {
    const x = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (x && typeof x.files === "object" && typeof x.hours === "number" && typeof x.tolerance === "number") return x;
  } catch { /* unreadable or blocked storage: begin with the sample */ }
  return START;
}

export default function App() {
  const [base, setBase] = useState<Base | null>(null);
  const [shown, setShown] = useState<{ given: Given; review: Review } | null>(null);
  const [problem, setProblem] = useState("");
  const [open, setOpen] = useState("rent");
  const [own, setOwn] = useState(false);
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef<Given>(START);
  const running = useRef<AbortController | null>(null);

  /** Shows the answer to the newest question only. A refused question leaves the page as it was. */
  const show = useCallback(async (given: Given): Promise<Review | null> => {
    running.current?.abort();
    const mine = (running.current = new AbortController());
    const before = latest.current;
    latest.current = given;
    try {
      const review = await call<Review>("/api/review", given, mine.signal);
      if (mine.signal.aborted) return null;
      setShown({ given, review });
      setProblem("");
      try { localStorage.setItem(KEY, JSON.stringify(given)); } catch { /* the page works without it */ }
      return review;
    } catch (e) {
      if (mine.signal.aborted) return null;
      latest.current = before;
      throw e;
    }
  }, []);

  const tryShow = useCallback(async (given: Given) => { try { return await show(given); } catch (e) { setProblem(saying(e)); return null; } }, [show]);

  const start = useCallback(async () => {
    setProblem("");
    try {
      setBase(await call<Base>("/api/programs"));
      try { await show(stored()); } catch { await show(START); }
    } catch (e) { setProblem(saying(e)); }
  }, [show]);
  useEffect(() => { void start(); }, [start]);

  if (!base || !shown) return <main><h1>Would your data tests notice?</h1><p>{problem || "Planting 32 mistakes in copies of three warehouses. The first visit takes a few seconds."}</p>{problem && <button className="go" onClick={() => void start()}>Try again</button>}</main>;

  const { given, review } = shown;
  const p = review.programs.find((x) => x.id === open) ?? review.programs[0];
  const add = async () => {
    setBusy(true);
    try {
      const before = review.reach;
      const { files } = await call<{ files: Record<string, string> }>("/api/add", latest.current);
      const after = await show({ ...latest.current, files });
      if (after) setSaid(`Added and run again: ${before - after.reach} more ${before - after.reach === 1 ? "mistake is" : "mistakes are"} stopped, ${after.reach} still get through.`);
    } catch (e) { setProblem(saying(e)); } finally { setBusy(false); }
  };
  const reset = () => { setSaid(""); setOwn(false); setOpen("rent"); void tryShow(START); };
  const changed = Object.keys(given.files).length > 0 || given.hours !== START.hours || given.tolerance !== START.tolerance;

  return <main>
    <header>
      <p className="kicker">Data test review, three client programs</p>
      <h1>{review.green === review.tests ? `All ${review.tests}` : `${review.green} of ${review.tests}`} data tests are green. <em>{review.reach} of {review.planted}</em> planted mistakes still reach the client.</h1>
      <p className="lead">Green tests say the data is fine today. To see if they would notice trouble, this page plants common mistakes in a copy of each program's warehouse, runs the tests, and compares the client's report with the right one.</p>
      <div className="row"><button onClick={() => setOwn(!own)} aria-expanded={own}>{own ? "Back to the three programs" : "Try your own table"}</button><button onClick={reset} disabled={!changed && !own}>Reset sample data</button></div>
    </header>
    {problem && <p className="problem" role="alert">{problem}</p>}
    {own ? <OwnTable /> : <>
      <Week review={review} given={given} set={(x) => { setSaid(""); void tryShow({ ...latest.current, ...x }); }} add={add} busy={busy} said={said} open={setOpen} />
      <nav aria-label="Programs">{review.programs.map((x) => <button key={x.id} aria-pressed={x.id === p.id} onClick={() => setOpen(x.id)}>
        <b>{x.name}</b><span>{many(x.tests, "test")}, <strong className={x.reach ? "hot" : ""}>{x.reach} of {x.faults.length} get through</strong></span></button>)}</nav>
      <Mistakes key={p.id} p={p} tolerance={given.tolerance} />
      <Files key={p.id + (given.files[p.id] ?? "")} p={p} text={given.files[p.id] ?? base.files[p.id]} original={base.files[p.id]} sql={base.sql[p.id]} kinds={base.kinds}
        run={(text) => show({ ...latest.current, files: { ...latest.current.files, [p.id]: text } }).then(() => setSaid(""))} />
      <Note p={p} />
      <Template review={review} />
    </>}
    <footer>The programs, counties, people and figures are invented, and so is the count of how often each mistake happened. Your changes stay in this browser.</footer>
  </main>;
}

function Num({ label, unit, value, min, max, step, set }: { label: string; unit: string; value: number; min: number; max: number; step: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const read = (t: string) => (t.trim() !== "" && Number(t) >= min && Number(t) <= max ? Number(t) : null);
  return <label>{label}<span className="field"><input type="number" inputMode="decimal" value={text} min={min} max={max} step={step} aria-invalid={read(text) === null}
    onChange={(e) => { setText(e.target.value); const n = read(e.target.value); if (n !== null) set(n); }} onBlur={() => { if (read(text) === null) setText(String(value)); }} /> {unit}</span>
    {read(text) === null && <small className="hot">from {min} to {max}</small>}</label>;
}

function Week({ review, given, set, add, busy, said, open }: { review: Review; given: Given; set: (x: Partial<Given>) => void; add: () => void; busy: boolean; said: string; open: (id: string) => void }) {
  const tests = review.programs.flatMap((p) => p.plan.tests.map((t) => ({ p, t })));
  return <section className="week">
    <div className="ask">
      <Num label="Time for new tests this week" unit="hours" value={given.hours} min={0} max={80} step={0.5} set={(hours) => set({ hours })} />
      <Num label="A county figure may be off by" unit="%" value={given.tolerance} min={0} max={100} step={0.5} set={(tolerance) => set({ tolerance })} />
    </div>
    <div>
      <h2>{tests.length === 0 ? (review.reach === 0 ? "Nothing gets through" : "No test to add for this time") : `Add ${many(tests.length, "test")} this week`}</h2>
      {tests.length === 0 ? <p>{review.reach === 0 ? "Each planted mistake that moves a report is stopped." : given.hours * 60 < 10 ? "Give it at least ten minutes." : "What still gets through needs more time, a control figure from the sender, or a reviewer. The list below says which."}</p>
        : <p>Such mistakes reached the client about {number(review.yearly)} times in the last year. With these tests it would have been <b>{number(review.after)}</b>. They take {time(review.minutes)}.</p>}
      {tests.length > 0 && <div className="scroll"><table><thead><tr><th>Who</th><th>Test to add</th><th>Time</th><th>What it notices</th></tr></thead>
        <tbody>{tests.map(({ p, t }) => <tr key={p.id + t.label}><td><button className="plain" onClick={() => open(p.id)}>{p.owner}, {p.name}</button></td><td><code>{t.label}</code></td><td className="nw">{time(t.minutes)}</td><td>{t.sees.join(". ")}.</td></tr>)}</tbody></table></div>}
      <div className="row">{tests.length > 0 && <button className="go" disabled={busy} onClick={add}>{busy ? "Adding and running" : "Add these tests and run again"}</button>}{said && <span role="status"><b>{said}</b></span>}</div>
    </div>
  </section>;
}

function Note({ p }: { p: Program }) {
  const [said, setSaid] = useState("");
  const text = reviewNote(p);
  const copy = async () => { try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow copying. Select the text instead."); } };
  return <section><h2>Review note for {p.owner}</h2><p>Written from the results above, for the pull request or the next one-to-one.</p><blockquote>{text}</blockquote>
    <div className="row"><button onClick={() => void copy()}>Copy the note</button>{said && <span role="status">{said}</span>}</div></section>;
}

function Template({ review }: { review: Review }) {
  if (review.template.length === 0) return null;
  return <section><h2>For the starting template</h2><p>More than one program lacks these kinds of test. Put them in the file that each new program begins with.</p>
    <ul>{review.template.map((t) => <li key={t.kind}><code>{t.kind}</code>: {t.programs.join(", ")}</li>)}</ul></section>;
}
