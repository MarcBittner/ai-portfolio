import { type CSSProperties, useEffect, useRef, useState } from "react";
import { type Desk, type Fault, type Person, type Pick, Problem, type Replayed, type Report, type Rules, TODAY, replay, sample, trace } from "./api";
import { Own } from "./Own";
import { Mark, Timeline, stateOf } from "./Timeline";
import { FAULTS, STATES, STOPS, faultTitle, many } from "./text";

const KEY = "exposure-gap-trace-desk", SHOWN = 12;

function kept(): Desk | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

const gaps = (t: { missing: number; old: number }) => t.missing + t.old;
const trouble = (p: Person) => p.rows.filter((r) => stateOf(r) !== "OK").length;

function firstPick(r: Report): Pick | null {
  const person = r.people.find((p) => p.rows.some((x) => x.now === "MISSING")) ?? r.people.find((p) => p.rows.length > 0);
  const row = person?.rows.find((x) => x.now === "MISSING") ?? person?.rows[0];
  return person && row ? { person: person.label, item: row.id } : null;
}

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);
  const [own, setOwn] = useState(false);
  const [stop, setStop] = useState(false);
  const [last, setLast] = useState<Replayed | null>(null);
  const [copied, setCopied] = useState("");
  const turn = useRef(0);

  /** Shows a new state only once the server has traced it, so a refused file never replaces a good one. */
  async function show(next: Desk): Promise<boolean> {
    const mine = ++turn.current;
    setBusy(true);
    try {
      let wanted = next, r = await trace(next);
      if (!wanted.pick) {
        wanted = { ...next, pick: firstPick(r) };
        if (wanted.pick) r = await trace(wanted);
      }
      if (mine !== turn.current) return false;
      setDesk(wanted);
      setReport(r);
      setProblem(null);
      setCopied("");
      try { sessionStorage.setItem(KEY, JSON.stringify(wanted)); } catch { /* the desk works without it, only a reload starts over */ }
      return true;
    } catch (e) {
      if (mine === turn.current) setProblem(e as Problem);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }

  async function reset() {
    setLast(null);
    setStop(false);
    setOwn(false);
    try {
      await show({ files: await sample(), rules: TODAY, done: [], pick: null });
    } catch (e) {
      setProblem(e as Problem);
    }
  }

  useEffect(() => {
    const old = kept();
    if (old) void show(old);
    else void reset();
  }, []);

  // A refusal can come from a button far down the page.
  useEffect(() => { if (problem) document.getElementById("problem")?.scrollIntoView({ block: "center" }); }, [problem]);

  if (!desk || !report) {
    return (
      <main>
        <h1>Exposure gap trace desk</h1>
        {problem ? <><p className="bad" role="alert">{problem.message}</p><div className="row">{!problem.refused && kept() && <button className="go" onClick={() => void show(kept()!)}>Try again</button>}<button onClick={() => void reset()}>Load the sample data</button></div></> : <p>Loading the data and tracing it. This takes a few seconds.</p>}
      </main>
    );
  }

  const choose = (rules: Rules) => { setLast(null); void show({ ...desk, rules }); };
  const pick = (p: Pick) => void show({ ...desk, pick: p });
  async function run(how: { stop?: boolean; again?: boolean }) {
    setBusy(true);
    try {
      const r = await replay(desk!, how);
      setLast(r);
      setStop(false);
      await show({ ...desk!, done: r.done });
    } catch (e) {
      setProblem(e as Problem);
      setBusy(false);
    }
  }

  const { now, after } = report;
  const first = firstPick(report);
  const lost = report.people.some((p) => p.label === first?.person && p.rows.some((x) => x.id === first?.item && x.now === "MISSING")) ? first : null;
  const title = now.expected === 0 ? "No sample or lab result in these files belongs to a person in them."
    : gaps(now) + now.wrong === 0 ? `All ${now.expected} entries are in the right record.`
    : desk.done.length > 0 && report.replay.length > 0 ? `The replay stopped. ${many(gaps(now), "gap")} left, ${desk.done.length} of ${desk.done.length + report.replay.length} messages done.`
    : `${now.people} of ${report.people.length} people have an exposure record with errors. Every interface reported success.`;

  const untouched = JSON.stringify(desk.rules) === JSON.stringify(TODAY);

  return (
    <>
      <p className="banner">{desk.own ? "These are your own files. Do not use real personal data or controlled information here." : "Invented people, sites and readings. This is not controlled information."}</p>
      <header>
        <strong>Exposure gap trace desk</strong>
        <div className="row">
          <button onClick={() => setOwn(!own)} aria-expanded={own}>Use your own files</button>
          <button onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>
      <main aria-busy={busy}>
        {own && <Own files={desk.files} problem={problem} busy={busy} onClose={() => { setOwn(false); setProblem(null); }}
          onTrace={(files) => void show({ files, rules: TODAY, done: [], pick: null, own: true }).then((ok) => { if (ok) { setOwn(false); setLast(null); } })} />}
        <section className="lead">
          <h1>{title}</h1>
          <p>For developers who run the interfaces between personnel, hygiene and lab systems and an exposure record. Find the stop that lost a sample, test the repair, then replay only what was lost.</p>
          {lost && <div><button className="go" onClick={() => { pick(lost); document.getElementById("trace")?.scrollIntoView({ block: "center" }); }}>See where {lost.item} was lost</button></div>}
          {problem && !(own && problem.file) && <p id="problem" className="bad" role="alert">{problem.file ? `${problem.file}: ` : ""}{problem.message}</p>}
          {report.warnings.map((w) => <p className="warn" key={w}>{w}</p>)}
          <Path report={report} />
          <p className="small">One entry is one sample or lab result in one person's record. The interface and its faults are simulated by this demo.</p>
        </section>
        <section aria-labelledby="s1">
          <h2 id="s1">1. Follow a lost sample</h2>
          <People report={report} pick={desk.pick} onPick={pick} />
        </section>
        <section aria-labelledby="s2">
          <h2 id="s2">2. Choose the repair</h2>
          <p>Each count assumes the other rules as you have set them. Repairing one stop can bring up a fault behind it.</p>
          {desk.done.length > 0 && <p className="row">The rules are fixed while replayed messages are in the record. <button onClick={() => { setLast(null); void show({ ...desk, done: [] }); }}>Undo the replay</button></p>}
          <div className="faults">
            {report.faults.map((f) => <FaultRow key={f.key + (f.code ?? "")} fault={f} rules={desk.rules} fixed={desk.done.length > 0} onChoose={choose} />)}
          </div>
        </section>
        <section aria-labelledby="s3">
          <h2 id="s3">3. Replay what was lost</h2>
          <p className={after.wrong > 0 || untouched && gaps(after) > 0 ? "verdict stop" : "verdict"} role="status">
            {untouched && gaps(after) + after.wrong > 0 ? `Today's rules made these errors, so a replay would repeat them. Choose the repair in step 2 first.`
              : after.wrong > 0 ? `These rules put ${many(after.wrong, "entry", "entries")} into the wrong person's record. The replay is blocked.`
              : gaps(after) > 0 ? `These rules leave ${many(gaps(after), "gap")} and write nothing into a wrong record.`
              : "These rules close every gap and write nothing into a wrong record."}
          </p>
          {report.replay.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th scope="col">Message</th><th scope="col">Holds</th><th scope="col">Entries it changes</th><th scope="col">Sent as</th></tr></thead>
                <tbody>{report.replay.map((m) => <tr key={m.message}><th scope="row">{m.message}</th><td>{m.items}</td><td>{m.changes}</td><td>{many(desk.rules.count === "REFUSE" ? m.parts : 1, "message")}</td></tr>)}</tbody>
              </table>
            </div>
          )}
          <div className="row">
            {report.replay.length > 0 && <button className="go" disabled={busy || after.wrong > 0} onClick={() => void run({ stop })}>{desk.done.length > 0 ? `Go on with ${many(report.replay.length, "message")}` : `Replay ${many(report.replay.length, "message")}`}</button>}
            {report.replay.length > 1 && <label className="tick"><input type="checkbox" checked={stop} onChange={(e) => setStop(e.target.checked)} /> Break the connection halfway</label>}
            {desk.done.length > 0 && <button disabled={busy || after.wrong > 0} onClick={() => void run({ again: true })}>Send the finished messages again</button>}
            {report.replay.length === 0 && desk.done.length === 0 && !untouched && <p>With these rules no message would change the record.</p>}
          </div>
          <div role="status">{last && <p className="told">{last.stopped ? "The connection broke. " : ""}{many(last.messages, "message")} sent, {many(last.changed, "entry", "entries")} changed{last.skipped > 0 ? `, ${many(last.skipped, "finished message")} skipped` : ""}.</p>}</div>
        </section>
        <section aria-labelledby="s4">
          <h2 id="s4">Correction note for the release</h2>
          <textarea readOnly className="note" aria-label="Correction note" rows={22} value={report.note} />
          <div className="row">
            <button onClick={() => navigator.clipboard.writeText(report.note).then(() => setCopied("Copied."), () => setCopied("The browser did not allow it. Select the text and copy it."))}>Copy the note</button>
            <span role="status">{copied}</span>
          </div>
        </section>
      </main>
    </>
  );
}

function Path({ report }: { report: Report }) {
  const total = report.stops[0].in, end = total - report.stops.reduce((n, s) => n + s.lost, 0);
  return (
    <ol className="path" aria-label="Entries that reach each stop">
      <li><Bar part={1} /><b>Sent</b><span>{many(total, "entry", "entries")}</span></li>
      {report.stops.map((s) => (
        <li key={s.key}><Bar part={total ? (s.in - s.lost) / total : 1} lost={total ? s.lost / total : 0} /><b>{STOPS[s.key]}</b>
          <span className={s.lost ? "bad" : ""}>{s.lost ? `${s.lost} ${s.key === "load" ? "outdated" : "lost"}` : "all passed"}</span></li>
      ))}
      <li><Bar part={total ? end / total : 1} /><b>In the record</b><span>{end} right{report.now.wrong > 0 && <span className="bad">, {report.now.wrong} in a wrong one</span>}</span></li>
    </ol>
  );
}

function Bar({ part, lost = 0 }: { part: number; lost?: number }) {
  return <i className="bar" aria-hidden="true"><i className="gone" style={{ "--p": `${lost * 100}%` } as CSSProperties} /><i className="kept" style={{ "--p": `${part * 100}%` } as CSSProperties} /></i>;
}

function People({ report, pick, onPick }: { report: Report; pick: Pick | null; onPick: (p: Pick) => void }) {
  const [all, setAll] = useState(false);
  const sites = [...new Set(report.people.flatMap((p) => p.stays.map((s) => s.site)))].sort();
  const ranked = report.people.length > SHOWN && !all ? [...report.people].sort((a, b) => trouble(b) - trouble(a)).slice(0, SHOWN) : report.people;
  const person = report.people.find((p) => p.label === pick?.person);
  const broke = report.hops?.find((h) => !h.ok);
  const shown = person && !ranked.includes(person) ? [...ranked, person] : ranked;
  return (
    <>
      <ul className="legend">
        {(["OK", "MISSING", "OLD", "WRONG", "RISK"] as const).map((s) => <li key={s}><svg viewBox="0 0 16 16" aria-hidden="true"><Mark state={s} /></svg>{STATES[s]}</li>)}
      </ul>
      <div className="trace">
        <div>
          <p className="small slide">Slide the chart sideways to see every month.</p>
          <Timeline people={shown} sites={sites} pick={pick} onPick={onPick} />
          {report.people.length > SHOWN && <button onClick={() => setAll(!all)}>{all ? `Show the ${SHOWN} with the most errors` : `Show all ${report.people.length} people`}</button>}
        </div>
        {pick && report.hops && (
          <div className="hops" id="trace">
            <h3>{pick.item} for {pick.person}</h3>
            <ol>{report.hops.map((h) => <li key={h.stop} className={h.ok ? "" : "broken"}><b>{h.stop === "load" ? "In the record" : STOPS[h.stop]}{h === broke ? ": lost or changed here" : ""}</b><p>{h.text}</p></li>)}</ol>
          </div>
        )}
      </div>
      <label className="row">Person
        <select value={person?.label ?? ""} onChange={(e) => {
          const p = report.people.find((x) => x.label === e.target.value), row = p?.rows.find((r) => stateOf(r) !== "OK") ?? p?.rows[0];
          if (p) onPick({ person: p.label, item: row?.id ?? "" });
        }}>{!person && <option value="">Choose a person</option>}{report.people.map((p) => <option key={p.label} value={p.label}>{p.label}: {many(trouble(p), "error")}</option>)}</select>
      </label>
      {person && (
        <details>
          <summary>All {person.rows.length} entries of {person.label}, ID {person.masked}</summary>
          <div className="scroll"><table>
            <thead><tr><th scope="col">Entry</th><th scope="col">Day at the site</th><th scope="col">Measured</th><th scope="col">Value</th><th scope="col">State</th><th scope="col">With your rules</th></tr></thead>
            <tbody>{person.rows.map((r) => (
              <tr key={r.id}>
                <th scope="row"><button className="link" onClick={() => onPick({ person: person.label, item: r.id })}>{r.id}</button></th>
                <td>{r.day}</td><td>{r.what}</td><td>{r.value}{r.over ? `, above ${r.limit}` : ""}</td>
                <td>{r.now ? STATES[r.now] : "Not in it, rightly"}{r.held ? `: ${r.held}` : ""}</td><td>{r.after ? STATES[r.after] : "Not in it, rightly"}</td>
              </tr>))}</tbody>
          </table></div>
        </details>
      )}
    </>
  );
}

function FaultRow({ fault: f, rules, fixed, onChoose }: { fault: Fault; rules: Rules; fixed: boolean; onChoose: (r: Rules) => void }) {
  const name = f.key + (f.code ?? "");
  function set(value: string) {
    if (f.key !== "site") return onChoose({ ...rules, [f.key]: value });
    const sites = { ...rules.sites };
    if (value) sites[f.code!] = value;
    else delete sites[f.code!];
    onChoose({ ...rules, sites });
  }
  return (
    <fieldset disabled={fixed}>
      <legend>{faultTitle(f)}</legend>
      <div className="proof">
        <p className="where">{STOPS[f.stop]}</p>
        {f.evidence.length ? <ul>{f.evidence.map((e) => <li key={e}>{e}</li>)}</ul> : <p>Nothing was lost here with these files.</p>}
      </div>
      <div className="options">
        {f.options.map((o) => {
          const [label, note] = f.key === "site" ? (o.value ? [`Map it to ${o.value}`, ""] : ["Leave the crosswalk as it is", "Runs today"]) : FAULTS[f.key].options[o.value];
          return (
            <label key={o.value} className={f.chosen === o.value ? "option on" : "option"}>
              <input type="radio" name={name} checked={f.chosen === o.value} onChange={() => set(o.value)} />
              <span><b>{label}</b>{note && <small>{note}</small>}</span>
              <span className="counts"><span className={o.gaps ? "bad" : ""}>{many(o.gaps, "gap")}</span><span className={o.wrong ? "bad" : ""}>{o.wrong} in a wrong record</span></span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
