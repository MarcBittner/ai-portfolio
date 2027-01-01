import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Files, type Key, type Replay, type Sample, type Sent, type Settings } from "./api";
import { Handover, OwnFiles, Repair } from "./Lower";
import { Notes } from "./Notes";
import { headline, notes, ORDER, OUTCOME, repairLine, wrong } from "./view";

type Saved = { settings: Settings; limit: number; sent: Sent | null };
const KEY = "right-chart";
const LIMIT = 4;

function restore(): Saved | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [files, setFiles] = useState<Files | null>(null);
  const [dayOne, setDayOne] = useState<Settings | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [limit, setLimit] = useState(LIMIT);
  const [data, setData] = useState<Replay | null>(null);
  const [sent, setSent] = useState<Sent | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [changed, setChanged] = useState("");
  const turn = useRef(0);

  const replay = useCallback(async (f: Files | null, first: Settings, s: Settings, l: number) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await call<Replay>("/api/replay", { files: f, day_one: first, settings: s, limit: l });
      if (mine !== turn.current) return false;
      setData(r); setSettings(s); setLimit(l); setDayOne(first); setFiles(f); setError("");
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const start = useCallback(async (keep: boolean) => {
    try {
      const s = await call<Sample>("/api/sample");
      const saved = keep ? restore() : null;
      setSample(s);
      setChanged("");
      let ok = saved ? await replay(null, s.day_one, saved.settings, saved.limit) : false;
      setSent(ok && saved ? saved.sent : null);
      if (!ok) ok = await replay(null, s.day_one, s.day_one, LIMIT);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [replay]);

  useEffect(() => { void start(true); }, [start]);
  useEffect(() => {
    // Only the sample's progress is kept in the tab, never a visitor's files.
    try {
      if (settings && !files) sessionStorage.setItem(KEY, JSON.stringify({ settings, limit, sent }));
      if (files) sessionStorage.removeItem(KEY);
    } catch { /* private mode: progress is lost on reload */ }
  }, [settings, limit, sent, files]);

  if (!sample || !data || !settings || !dayOne) {
    return (
      <main className="start">
        <h1>Did every visit note reach the right chart?</h1>
        {error ? <><p role="alert">{error}</p><button className="main" onClick={() => void start(true)}>Try again</button></> : <p>Replaying the clinic's day…</p>}
      </main>
    );
  }

  const change = async (key: Key, value: string | number, from = data) => {
    const was = from.run.counts;
    const label = sample.choices[key].find((c) => c.value === value)?.label ?? `${value} minutes`;
    if (await replay(files, dayOne, { ...settings, [key]: value }, limit)) {
      setChanged(`Changed: ${sample.labels[key]} → ${label}. Before: ${wrong(was)} misfiled, ${was.held} held, ${was.right} right.`);
    }
  };
  const reset = async () => {
    await start(false);
    window.scrollTo({ top: 0 });
  };
  const { run, verdict, advice } = data;
  const untouched = JSON.stringify(settings) === JSON.stringify(dayOne);

  return (
    <>
      <header>
        <div>
          <p className="eyebrow">{files ? "Your own files" : "Sample: Monday 11 January 2027, a clinic's first day with an AI scribe"}</p>
          <h1>Did every visit note reach the right chart?</h1>
          <p className="lead">For the engineer on site who connects an AI scribe to a clinic's EHR. The EHR answers "accepted" even when a note lands on the wrong visit. Replay the day, change the setting that caused it, then repair the charts.</p>
        </div>
        <button onClick={() => void reset()} disabled={busy}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        {error && <p className="error" role="alert">{error}</p>}

        <section className={`verdict ${verdict.go ? "go" : "hold"}`} aria-live="polite">
          <div className="stamp"><b>{verdict.go ? "GO" : "HOLD"}</b><span>next clinic day</span></div>
          <div className="grow">
            <h2>{untouched ? "" : "With these settings: "}{headline(data)}</h2>
            <div className="bar" aria-hidden="true">
              {ORDER.filter((o) => run.counts[o]).map((o) => <i key={o} className={o} style={{ flexGrow: run.counts[o] }} />)}
            </div>
            <ul className="legend">
              {ORDER.filter((o) => run.counts[o] || ["right", "held", "wrong_patient", "wrong_visit"].includes(o)).map((o) => <li key={o}><i className={o} /><b>{run.counts[o]}</b> {OUTCOME[o]}</li>)}
            </ul>
            {verdict.reasons.length > 0 && <ul className="reasons">{verdict.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
            {!verdict.go && advice.length > 0 && <p className="next"><a href="#cause">Next: press "{advice[0].action}" below</a></p>}
            {verdict.go && data.repair.messages.length > 0 && <p>{sent && sent.counts.confirmed === data.repair.messages.length ? "The setup is ready, and the repair of day one is sent: " : "The setup is ready. Day one still has to be put right: "}<a href="#repair">{repairLine(sent, data.repair.messages.length)}</a></p>}
          </div>
        </section>

        <section id="cause">
          <h2>1. What caused it</h2>
          {changed && <p className="changed" role="status">{changed} {!untouched && <button className="link" disabled={busy} onClick={() => { void replay(files, dayOne, dayOne, limit); setChanged(""); }}>Back to day-one settings</button>}</p>}
          {advice.length > 0 && <p className="hint">Each change below was tried alone on the whole day. Press one to replay the day with it.</p>}
          <div className="cards">
            {advice.map((a) => (
              <article key={a.setting}>
                <h3>{a.title}</h3>
                <p>{a.because}</p>
                <dl>
                  <div><dt>Misfiled</dt><dd>{a.wrong_before} → <b>{a.wrong_after}</b></dd></div>
                  <div><dt>Held</dt><dd>{a.held_before} → <b>{a.held_after}</b></dd></div>
                  <div><dt>Right</dt><dd>{a.right_before} → <b>{a.right_after}</b></dd></div>
                </dl>
                <button className="main" disabled={busy} onClick={() => void change(a.setting, a.value)}>{a.action}</button>
              </article>
            ))}
          </div>
          {!advice.length && <p className="calm">{data.tried.length ? "No single change makes this day better. The list below shows what each one would do." : "Without the clinic's visit list nobody can say which notes are wrong, so no change is advised. The field counts below still help."}</p>}
          <details>
            <summary>What the feed says about each field</summary>
            <p>{run.messages} messages read, {run.visits} booked visits, {run.unused} messages of a kind this page does not use. PV1-7 and AIP-3 name different people on {data.evidence.differ} of {data.evidence.appointments} appointments.</p>
            <div className="scroll"><table>
              <thead><tr><th>Field</th><th>Filled</th><th>Different values</th><th>Known visit numbers</th><th>Known account numbers</th><th>Most repeated</th></tr></thead>
              <tbody>{data.evidence.fields.map((f) => <tr key={f.field}><td>{f.field}</td><td>{f.filled} of {data.evidence.appointments}</td><td>{f.different}</td><td>{f.visits}</td><td>{f.accounts}</td><td>{f.most > 1 ? `${f.shared}, ${f.most} times` : "none repeats"}</td></tr>)}</tbody>
            </table></div>
          </details>
          {data.tried.length > 0 && <details>
            <summary>All {data.tried.length} changes that were tried</summary>
            <div className="scroll"><table>
              <thead><tr><th>Setting</th><th>Change to</th><th>Misfiled</th><th>Refused</th><th>Held</th><th>Right</th></tr></thead>
              <tbody>{data.tried.map((t) => <tr key={t.setting + t.value}><td>{t.title}</td><td>{t.label}</td><td>{t.wrong_after}</td><td>{t.counts.refused}</td><td>{t.held_after}</td><td>{t.right_after}</td></tr>)}</tbody>
            </table></div>
          </details>}
          {run.problems.length > 0 && <details open><summary>{run.problems.length} messages could not be read</summary><ul>{run.problems.slice(0, 50).map((p) => <li key={p}>{p}</li>)}</ul></details>}
        </section>

        <section>
          <h2>Site setup</h2>
          <p className="hint">Change any of these and the day is replayed.</p>
          <div className="form">
            {(Object.keys(sample.labels) as Key[]).map((k) => (
              <label key={k}>{sample.labels[k]}
                <select value={String(settings[k])} disabled={busy} onChange={(e) => void change(k, k === "window" ? Number(e.target.value) : e.target.value)}>
                  {sample.choices[k].map((c) => <option key={c.value} value={String(c.value)}>{c.label}</option>)}
                </select>
              </label>
            ))}
            <label>Notes the clinic can file by hand in a day
              <select value={limit} disabled={busy} onChange={(e) => void replay(files, dayOne, settings, Number(e.target.value))}>
                {[0, 2, 4, 6, 8, 10, 15, 20, 40].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
          </div>
        </section>

        <Notes key={files ? "own" : "sample"} data={data} query={sample.query} settings={settings} />
        <Repair files={files} dayOne={dayOne} data={data} sent={sent} setSent={setSent} />
        <Handover files={files} dayOne={dayOne} settings={settings} limit={limit} sent={sent} />
        <OwnFiles sample={sample.files} busy={busy} check={async (f) => {
          if (await replay(f, settings, settings, limit)) {
            setSent(null); setChanged("");
            window.scrollTo({ top: 0 });
            return true;
          }
          return false;
        }} error={error} />
      </main>
      <footer>The clinic, people and notes are invented. No model runs here: the same day always gives the same answer. {notes(run.total)} in this replay.</footer>
    </>
  );
}
