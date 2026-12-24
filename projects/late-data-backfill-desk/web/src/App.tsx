import { useEffect, useRef, useState } from "react";
import { Grid } from "./Grid";
import type { Delivery, Plan, Proof, Stage, Start } from "./types";
import { count, headline, ledger, shortDay, usd } from "./view";

interface Saved { client: string; history: (Delivery & { title: string })[] }
const KEY = "late-data-desk";

function load(): Saved {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "") as Saved;
    if (typeof s.client === "string" && Array.isArray(s.history)) return s;
  } catch { /* a new visitor, or storage is off */ }
  return { client: newClient(), history: [] };
}
function newClient() {
  return Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
}
const bare = ({ kind, csv, unit }: Delivery): Delivery => ({ kind, csv, unit });

export function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [saved, setSaved] = useState<Saved>(load);
  const [pick, setPick] = useState(0);
  const [file, setFile] = useState<Delivery>({ kind: "page_views", csv: "", unit: "usd" });
  const [plan, setPlan] = useState<Plan | null>(null);
  const [stage, setStage] = useState<Stage>({ at: "file" });
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const turn = useRef(0);
  const now = useRef<HTMLElement>(null);

  useEffect(() => {
    fetch("/api/start").then((r) => (r.ok ? r.json() : Promise.reject())).then((s: Start) => {
      setStart(s);
      setFile(bare(s.samples[0]));
    }).catch(() => setError("The desk does not answer. Reload the page to try again."));
  }, []);
  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* the desk works without it */ }
  }, [saved]);

  async function send<T>(action: string, what: string, extra = {}, delivery = file): Promise<{ status: number; body: T & { error?: string } } | null> {
    const mine = ++turn.current;
    setBusy(what);
    setError("");
    try {
      const r = await fetch(`/api/${action}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client: saved.client, history: saved.history.map(bare), delivery, ...extra }),
      });
      const body = (await r.json()) as T & { error?: string };
      if (mine !== turn.current) return null;
      setBusy("");
      if (!r.ok && r.status !== 409) { setError(body.error ?? "The desk could not do this."); return null; }
      return { status: r.status, body };
    } catch {
      if (mine === turn.current) { setBusy(""); setError("The desk does not answer. Your file is still here. Try the button again."); }
      return null;
    }
  }

  function choose(i: number) {
    turn.current++;
    setPick(i);
    setFile(start!.samples[i] ? bare(start!.samples[i]) : { kind: "page_views", csv: start!.columns.page_views.join(",") + "\n", unit: "usd" });
    setPlan(null); setStage({ at: "file" }); setBusy(""); setError("");
    // On a phone the files are below the question, so a press on one would seem to do nothing.
    if (start!.samples[i] && now.current && now.current.getBoundingClientRect().top < 0) now.current.scrollIntoView();
  }
  function edit(change: Partial<Delivery>) {
    turn.current++;
    setFile({ ...file, ...change });
    setPlan(null); setStage({ at: "file" }); setBusy(""); setError("");
  }
  async function makePlan(delivery = file) {
    const r = await send<Plan>("plan", "Planning…", {}, delivery);
    if (r) { setPlan(r.body); setStage({ at: "planned" }); }
  }
  async function run(crash: boolean) {
    const r = await send<{ ran: number; skipped: number; done: number }>("run", "Rebuilding…", { crash });
    if (!r) return;
    if (r.status === 409) setStage({ at: "crashed", done: r.body.done, text: r.body.error ?? "" });
    else setStage({ at: "built", ran: r.body.ran, skipped: r.body.skipped });
  }
  async function prove() {
    const r = await send<Proof>("prove", "Rebuilding everything to compare…");
    if (r) setStage({ at: "proved", proof: r.body });
  }
  async function publish(proof: Proof) {
    const r = await send<{ published: number }>("publish", "Publishing…");
    if (!r) return;
    const sent = start!.samples[pick];
    setStage({ at: "published", steps: r.body.published, proof });
    setSaved({ ...saved, history: [...saved.history, { ...file, title: sent && sent.csv === file.csv ? sent.title : "Your own file" }] });
  }
  function reset() {
    setSaved({ client: newClient(), history: [] });
    if (start) choose(0);
  }

  if (!start) return <main><h1>Late data desk</h1><p>{error || "Loading the warehouse…"}</p></main>;
  const sample = start.samples[pick];
  const proof = "proof" in stage ? stage.proof : null;
  const cents = plan?.check.findings.some((f) => f.code === "LOOKS_LIKE_CENTS");
  const full = saved.history.length >= 6;
  const steps = plan?.steps.length ?? 0;
  const rawOnly = steps === 0 && (plan?.check.changed ?? 0) > 0;
  return (
    <main>
      <header>
        <div>
          <h1>Late data desk</h1>
          <p>For the data engineer of a news site. A file came late, or a partner corrected old numbers. This desk finds the days of the report that are wrong now, rebuilds only those, and checks the result before it is published.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <div className="layout">
        <section>
          <h2>Files that came in today, {shortDay(start.today)}</h2>
          <div className="files" role="group" aria-label="Files">
            {start.samples.map((x, i) => (
              <button key={x.title} aria-pressed={i === pick} onClick={() => choose(i)}>
                {x.title}{saved.history.some((h) => h.title === x.title) && <small> published</small>}
              </button>
            ))}
            <button aria-pressed={pick === start.samples.length} onClick={() => choose(start.samples.length)}>Your own file</button>
          </div>
          <details open={pick === start.samples.length} key={pick}>
            <summary>See or edit the file</summary>
            {!sample && <p className="small">Paste page views or ad revenue as CSV. Articles are a01 to a20, days are {start.days[0]} to {start.days[34]}.</p>}
            <div className="row">
              <label>Content
                <select value={file.kind} onChange={(e) => {
                  const kind = e.target.value as Delivery["kind"];
                  const untouched = file.csv.trim() === start.columns[file.kind].join(",");
                  edit({ kind, ...(untouched ? { csv: start.columns[kind].join(",") + "\n" } : {}) });
                }}>
                  <option value="page_views">Page views</option><option value="ad_revenue">Ad revenue</option>
                </select>
              </label>
              {file.kind === "ad_revenue" && <label>Amounts are in
                <select value={file.unit} onChange={(e) => edit({ unit: e.target.value as Delivery["unit"] })}><option value="usd">Dollars</option><option value="cents">Cents</option></select>
              </label>}
            </div>
            <label>CSV
              <textarea spellCheck={false} rows={9} value={file.csv} onChange={(e) => edit({ csv: e.target.value })} />
            </label>
          </details>
        </section>

        <section className="now" ref={now}>
          <p className="headline" aria-live="polite">{headline(start, plan, stage, sample?.ask ?? "Which days does your own file make wrong?")}</p>
          {stage.at === "file" && <p className="muted">{sample?.note ?? "Paste it into the field CSV, then press Plan the rebuild."} The nightly job rebuilds only the last {start.habit.length} days, {shortDay(start.habit[0])} to {shortDay(start.habit[2])}.</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <div className="buttons">
            {busy ? <button className="primary" disabled>{busy}</button> : <>
              {stage.at === "file" && <button className="primary" disabled={full} onClick={() => void makePlan()}>Plan the rebuild</button>}
              {stage.at === "planned" && steps > 0 && <>
                <button className="primary" onClick={() => void run(true)}>Run and crash halfway</button>
                <button onClick={() => void run(false)}>Run all {steps} steps</button>
              </>}
              {stage.at === "planned" && cents && <button className="primary" onClick={() => { const d: Delivery = { ...file, unit: "cents" }; setFile(d); void makePlan(d); }}>Read the amounts as cents</button>}
              {stage.at === "crashed" && <button className="primary" onClick={() => void run(false)}>Resume</button>}
              {(stage.at === "built" || (stage.at === "planned" && rawOnly)) && <button className="primary" onClick={() => void prove()}>Compare with a full rebuild</button>}
              {stage.at === "proved" && <button className="primary" disabled={stage.proof.plan.wrong_rows > 0} onClick={() => void publish(stage.proof)}>Publish {steps ? count(steps, "table day") : "the corrected rows"}</button>}
              {(stage.at === "published" || (stage.at === "planned" && steps === 0 && !cents && !rawOnly)) && <button className="primary" onClick={() => choose((pick + 1) % (start.samples.length + 1))}>Next file</button>}
            </>}
          </div>
          {full && stage.at === "file" && <p className="small">Six files are published. Press Reset sample data to go on.</p>}
          {plan && <CheckReport plan={plan} />}
          {steps > 0 && (
            <div className="ledger">
              <h3>Steps, in the order they run</h3>
              <ul>
                {ledger(start, plan, stage).map((x) => <li key={x.model}><code>{x.model}</code><progress max={x.steps} value={x.done} aria-label={x.model} /><span>{x.done} of {x.steps} {x.model === "article_week" ? "week" : "day"}{x.steps === 1 ? "" : "s"}</span></li>)}
              </ul>
            </div>
          )}
          {stage.at === "file" && (
            <div className="rules">
              <h3>Why one late page view reaches further than its own day</h3>
              <ul>
                <li><b>Sessions:</b> it can join two visits across midnight, so the next day loses one.</li>
                <li><b>Signup credit:</b> a signup counts for the last article read in the 7 days before, so credit up to a week later can move.</li>
                <li><b>Ad revenue:</b> a network's daily amount is split by views, so all articles of the day shift.</li>
              </ul>
            </div>
          )}
        </section>
      </div>

      <section>
        <h2>Which days of which table</h2>
        <Grid start={start} plan={plan} stage={stage} />
      </section>

      {proof && (
        <section>
          <h2>Is the result right?</h2>
          <div className="scroll">
            <table className="ways">
              <thead><tr><th>Way to repair</th><th>Table days built</th><th>Wrong rows left</th></tr></thead>
              <tbody>
                <tr><td>Nightly job: the last {start.habit.length} days</td><td>{proof.habit.steps}</td><td className={proof.habit.wrong_rows ? "bad" : ""}>{proof.habit.wrong_rows.toLocaleString("en-US")}</td></tr>
                <tr className="best"><td>This plan</td><td>{proof.plan.steps}</td><td>{proof.plan.wrong_rows.toLocaleString("en-US")}</td></tr>
                <tr><td>Full rebuild</td><td>{proof.full.steps}</td><td>0</td></tr>
              </tbody>
            </table>
          </div>
          <p className="small muted">All three were built just now from the same raw rows. The full rebuild is the measure: each row of the other two was compared with it. All use the same SQL, so this finds missed days, not a wrong rule in the SQL. On a large warehouse, compare a sample. Ad revenue in the new report and in the network files differs by {usd(proof.revenue_gap)}.</p>
        </section>
      )}
      {proof && proof.changes.weeks.length > 0 && (
        <section>
          <h2>What readers of the weekly report will notice</h2>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Week from</th><th>Views</th><th>Sessions</th><th>Ad revenue</th><th>Signups with an article</th></tr></thead>
              <tbody>{proof.changes.weeks.map((w) => <tr key={w.week}><td><span className="only">Week from </span>{shortDay(w.week)}</td><Change name="Views" v={w.views} /><Change name="Sessions" v={w.sessions} /><Change name="Ad revenue" v={w.ad_revenue} money /><Change name="Signups with an article" v={w.signups} /></tr>)}</tbody>
            </table>
          </div>
          <h3>Articles that change most</h3>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Article</th><th>Week from</th><th>Views</th><th>Ad revenue</th><th>Signups</th></tr></thead>
              <tbody>{proof.changes.articles.map((a) => <tr key={a.week + a.title}><td>{a.title}</td><td data-name="Week from">{shortDay(a.week)}</td><Change name="Views" v={a.views} /><Change name="Ad revenue" v={a.ad_revenue} money /><Change name="Signups" v={a.signups} /></tr>)}</tbody>
            </table>
          </div>
        </section>
      )}
      <footer className="small muted">The site, its articles, visitors and ad networks are invented. Days are UTC. Each visitor works on a warehouse of their own.</footer>
    </main>
  );
}

function Change({ name, v: [a, b], money }: { name: string; v: number[]; money?: boolean }) {
  const show = (x: number) => (money ? usd(x) : x.toLocaleString("en-US"));
  if (show(a) === show(b)) return <td data-name={name} className="muted">{show(a)}</td>;
  return <td data-name={name}><span>{show(a)} → <b>{show(b)}</b></span></td>;
}

function CheckReport({ plan: { check } }: { plan: Plan }) {
  const parts = [[check.new, "new"], [check.changed, "corrected"], [check.known, "known already"], [check.repeated, "repeated in the file"], [check.set_aside.length, "set aside"]] as const;
  return (
    <div className="check">
      {!check.held && <p><b>{count(check.rows, "row")} read:</b> {parts.filter(([n]) => n > 0).map(([n, t]) => `${n.toLocaleString("en-US")} ${t}`).join(", ")}.</p>}
      <ul>
        {check.findings.map((f) => <li key={f.code + f.text} className={f.hold ? "hold" : ""}><b>{f.hold ? "Held" : "Note"}</b> <code>{f.code}</code> {f.text}</li>)}
        {check.set_aside.slice(0, 6).map((r) => <li key={r.line}><b>Line {r.line}</b> <code>{r.code}</code> {r.text} The row is not loaded.</li>)}
      </ul>
      {check.set_aside.length > 6 && <p className="small">and {count(check.set_aside.length - 6, "more row")} set aside.</p>}
    </div>
  );
}
