import { useEffect, useRef, useState } from "react";
import { loadSample, planWeek, type Engineer, type Plan, type Planned, type Setup, type Skill, type Week } from "./api";
import { blocks, change, dayCount, headline, percent, plural, promiseReasons, short, STATUS, status, whole, type Status } from "./view";

const KEEP = "edge-coverage-monday-plan";
const SKILLS: Skill[] = ["edge", "cloud", "network"];
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
const LINE = '{"ts":"2026-12-07T07:00:00Z","site":"dock-1","customer":"Oak","region":"eu-west-1","agent":"4.11.2","cams":8,"fps_want":10,"fps_got":9.6,"changed_pct":0,"events":3,"rejected":0,"queued":0,"buffer_gb":2,"buffer_max_gb":200,"clock_ms":12,"cert_days":90,"gpu_c":61}';

function kept(): Setup | undefined {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
    return Array.isArray(s?.team) && Array.isArray(s.planned) ? s : undefined;
  } catch {
    return undefined;
  }
}

function Copy({ text, what }: { text: string; what: string }) {
  const [said, setSaid] = useState("");
  const copy = () => navigator.clipboard.writeText(text).then(() => setSaid("Copied"), () => setSaid("Select the text and copy it by hand"));
  return <button onClick={copy} onBlur={() => setSaid("")} aria-live="polite">{said || `Copy ${what}`}</button>;
}

function Board({ setup, week, plan, fault, onFault, onDays }: { setup: Setup; week: Week; plan: Plan; fault?: string; onFault: (id: string) => void; onDays: (name: string, days: number) => void }) {
  return (
    <div className="scroll">
      <div className="board">
        <div className="who" />{DAYS.map((d) => <div className="day" key={d}>{d}</div>)}
        {setup.team.map((e) => (
          <div className="lane" key={e.name}>
            <div className="who">
              <b>{e.name}</b> <small>{e.place}, {e.skills.join(" and ") || "no skill set"}</small>
              <select aria-label={`Days ${e.name} is here`} value={e.days} onChange={(x) => onDays(e.name, Number(x.target.value))}>
                {[...new Set([0, 1, 2, 3, 4, 5, e.days])].sort((a, b) => a - b).map((d) => <option key={d} value={d}>{d === 0 ? "away all week" : `here ${plural(d, "day")}`}</option>)}
              </select>
            </div>
            {blocks(e, plan, setup.planned, week.faults).map((b, i) => {
              const inside = <><b>{b.text}</b>{b.back && <small>back {b.back}</small>}{b.kind === "dated" && <small>has a date</small>}</>;
              const style = { gridColumn: `span ${b.halves}` };
              return b.fault
                ? <button key={i} className={`block fix ${b.fault === fault ? "on" : ""}`} style={style} title={`${b.text}, back ${b.back}`} onClick={() => onFault(b.fault!)}>{inside}</button>
                : <div key={i} className={`block ${b.kind}`} style={style} title={b.text}>{inside}</div>;
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

function Team({ setup, onChange }: { setup: Setup; onChange: (s: Setup) => void }) {
  const [name, setName] = useState("");
  const [work, setWork] = useState("");
  const one = (i: number, e: Partial<Engineer>) => onChange({ ...setup, team: setup.team.map((x, k) => (k === i ? { ...x, ...e } : x)) });
  const item = (i: number, p: Partial<Planned>) => onChange({ ...setup, planned: setup.planned.map((x, k) => (k === i ? { ...x, ...p } : x)) });
  return (
    <section>
      <h2>Your team and what it had planned</h2>
      <div className="columns">
        <div>
          <div className="scroll"><table className="edit">
            <thead><tr><th>Engineer</th><th>Works in</th><th>Can fix</th><th /></tr></thead>
            <tbody>{setup.team.map((e, i) => (
              <tr key={e.name}>
                <td><b>{e.name}</b></td>
                <td><select aria-label={`Where ${e.name} works`} value={e.place} onChange={(x) => one(i, { place: x.target.value as "EU" | "US" })}><option>EU</option><option>US</option></select></td>
                <td><div className="ticks">{SKILLS.map((s) => <label key={s}><input type="checkbox" checked={e.skills.includes(s)} onChange={(x) => one(i, { skills: x.target.checked ? [...e.skills, s] : e.skills.filter((y) => y !== s) })} />{s}</label>)}</div></td>
                <td><button className="link" aria-label={`Remove ${e.name}`} onClick={() => onChange({ ...setup, team: setup.team.filter((_, k) => k !== i) })}>Remove</button></td>
              </tr>
            ))}</tbody>
          </table></div>
          <form className="row" onSubmit={(x) => { x.preventDefault(); onChange({ ...setup, team: [...setup.team, { name: name.trim(), place: "EU", skills: ["edge"], days: 5 }] }); setName(""); }}>
            <input aria-label="Name of a new engineer" placeholder="Name" maxLength={40} value={name} onChange={(x) => setName(x.target.value)} />
            <button disabled={!name.trim() || setup.team.length >= 8 || setup.team.some((e) => e.name === name.trim())}>Add engineer</button>
          </form>
        </div>
        <div>
          <div className="scroll"><table className="edit">
            <thead><tr><th>Planned work</th><th>Whose</th><th>Days</th><th>Date this week</th><th /></tr></thead>
            <tbody>{setup.planned.map((p, i) => (
              <tr key={i}>
                <td>{p.name}</td>
                <td><select aria-label={`Who does ${p.name}`} value={p.owner} onChange={(x) => item(i, { owner: x.target.value })}>{[...new Set([...setup.team.map((e) => e.name), p.owner])].map((n) => <option key={n}>{n}</option>)}</select></td>
                <td><select aria-label={`Days for ${p.name}`} value={p.days} onChange={(x) => item(i, { days: Number(x.target.value) })}>{[0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5].map((d) => <option key={d}>{d}</option>)}</select></td>
                <td><label className="tick"><input type="checkbox" aria-label={`${p.name} cannot move`} checked={p.fixed} onChange={(x) => item(i, { fixed: x.target.checked })} />cannot move</label></td>
                <td><button className="link" aria-label={`Remove ${p.name}`} onClick={() => onChange({ ...setup, planned: setup.planned.filter((_, k) => k !== i) })}>Remove</button></td>
              </tr>
            ))}</tbody>
          </table></div>
          <form className="row" onSubmit={(x) => { x.preventDefault(); onChange({ ...setup, planned: [...setup.planned, { name: work.trim(), owner: setup.team[0].name, days: 1, fixed: false }] }); setWork(""); }}>
            <input aria-label="Name of new planned work" placeholder="Planned work" maxLength={80} value={work} onChange={(x) => setWork(x.target.value)} />
            <button disabled={!work.trim() || setup.planned.some((p) => p.name === work.trim()) || !setup.team.length || setup.planned.length >= 20}>Add work</button>
          </form>
        </div>
      </div>
    </section>
  );
}

export function App() {
  const [setup, setSetup] = useState<Setup>();
  const [log, setLog] = useState<string | null>(null);
  const [week, setWeek] = useState<Week>();
  const [shown, setShown] = useState<"best" | "tickets">("best");
  const [site, setSite] = useState<string>();
  const [fault, setFault] = useState<string>();
  const [news, setNews] = useState<string[]>();
  const [error, setError] = useState("");
  const [logError, setLogError] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [customer, setCustomer] = useState("");
  const running = useRef<AbortController>(undefined);
  const wait = useRef<number>(undefined);

  const plan = async (s: Setup, l: string | null, before?: Week, pasted = false) => {
    running.current?.abort();
    const mine = (running.current = new AbortController());
    setBusy(true);
    try {
      const w = await planWeek(s, l, mine.signal);
      if (running.current !== mine) return false;
      setWeek(w);
      setError("");
      setNews(before && change(before, w));
      return true;
    } catch (e) {
      if (mine.signal.aborted) return false;
      if (pasted) setLogError((e as Error).message);
      else setError((e as Error).message);
      return false;
    } finally {
      if (running.current === mine) setBusy(false);
    }
  };

  const start = async (s?: Setup) => {
    try {
      const use = s ?? (await loadSample());
      setSetup(use);
      await plan(use, null);
    } catch (e) {
      setError((e as Error).message);
    }
  };
  useEffect(() => { void start(kept()); }, []);

  const edit = (s: Setup) => {
    setSetup(s);
    sessionStorage.setItem(KEEP, JSON.stringify(s));
    setBusy(true);
    clearTimeout(wait.current);
    wait.current = window.setTimeout(() => void plan(s, log, week), 200);
  };
  const reset = () => {
    clearTimeout(wait.current);
    sessionStorage.removeItem(KEEP);
    setLog(null); setText(""); setLogError(""); setSite(undefined); setFault(undefined); setShown("best"); setNews(undefined); setCustomer("");
    void start();
  };
  const useLog = async (l: string) => {
    setLogError("");
    if (!setup || !(await plan(setup, l, undefined, true))) return;
    setLog(l); setSite(undefined); setFault(undefined); setCustomer("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  if (!week || !setup)
    return <main><p className="brand">Edge Coverage Monday Plan</p><h1>{error ? "The week could not be loaded" : "Reading last week's log"}</h1>{error && <><p className="notice bad">{error}</p><div className="row"><button className="primary" onClick={() => { setError(""); void start(setup); }}>Try again</button><button onClick={() => { setError(""); reset(); }}>Reset sample data</button></div></>}</main>;

  const { up, bad, good } = headline(week);
  const now = week[shown];
  const regions = [...new Set(week.sites.map((s) => s.region))];
  const chosen = week.sites.find((s) => s.name === site);
  const lit = week.faults.find((f) => f.id === fault);
  const less = week.tickets.lost - week.best.lost;
  const writeTo = customer in week.customer_notes ? customer : Object.keys(week.customer_notes)[0];
  const stopped = Object.entries(week.best.stopped);
  const seen = [...new Set(week.sites.map((s) => status(s, week.faults)))];
  const pickFault = (id: string) => { setFault(id === fault ? undefined : id); setSite(undefined); };

  return (
    <main aria-busy={busy}>
      <div className="top"><p className="brand">Edge Coverage Monday Plan</p><button onClick={reset}>Reset sample data</button></div>
      <h1>{up} {bad ? <em>{bad}</em> : good}</h1>
      <p className="lead">For the manager of a team that keeps camera boxes running at customer sites. It reads {log === null ? "last week's log of the boxes (invented)" : "your log"}, finds the sites that see nothing, and plans who repairs what first.</p>
      <div className="row"><button className="primary" onClick={() => document.getElementById("plan")!.scrollIntoView({ behavior: "smooth" })}>See this week's plan</button><span className="hint">Or press a site to see what its log says.</span></div>
      {error && <p className="notice bad" role="alert">{error} The plan below is the one from before.</p>}

      <div className="columns">
        <section>
          <h2>What each site really does</h2>
          <div className="legend">{(Object.keys(STATUS) as Status[]).filter((s) => seen.includes(s)).map((s) => <span key={s}><i className={`dot ${s}`} />{STATUS[s]}</span>)}</div>
          {regions.map((r) => (
            <div className="region" key={r}><h3>{r}</h3><div className="tiles">{week.sites.filter((s) => s.region === r).map((s) => {
              const is = status(s, week.faults);
              return <button key={s.name} className={`tile ${is} ${lit && s.name in lit.sites ? "lit" : ""}`} aria-pressed={s.name === site} aria-label={`${s.name}: ${STATUS[is]}`} onClick={() => { setSite(s.name === site ? undefined : s.name); setFault(undefined); }}>{s.name}</button>;
            })}</div></div>
          ))}
          {chosen ? (
            <div className="notice">
              <b>{chosen.name}</b>, {chosen.customer}, {plural(chosen.cams, "camera")}: {STATUS[status(chosen, week.faults)].toLowerCase()}. Watched {percent(chosen.week)} of last week.
              {week.faults.filter((f) => chosen.name in f.sites).map((f) => <div key={f.id}>{f.title}: <code>{f.sites[chosen.name].evidence}</code></div>)}
              <details><summary>Last line of its log</summary><code>{Object.entries(chosen.last).map(([k, v]) => `${k} ${typeof v === "number" ? Number(v.toFixed(1)) : v}`).join(", ")}</code></details>
            </div>
          ) : null}
        </section>

        <section>
          <h2>{week.faults.length ? `${plural(week.faults.length, "repair")} to plan` : "Nothing to repair"}</h2>
          {week.faults.length > 0 && <div className="scroll"><table>
            <thead><tr><th>What is wrong</th><th className="num">Cameras</th><th className="num">Camera hours lost a day</th><th>Lost from</th></tr></thead>
            <tbody>{[...week.faults].sort((a, b) => b.daily - a.daily).map((f) => (
              <tr key={f.id} className={f.id === fault ? "on" : ""}>
                <td><button className="link" aria-pressed={f.id === fault} onClick={() => pickFault(f.id)}>{f.title}</button><small>{plural(Object.keys(f.sites).length, "site")}, {dayCount(f.days)} of {f.skill} work{f.needs_eu && ", by someone in the EU: the repair shows EU video"}</small></td>
                <td className="num">{f.cams}</td><td className="num">{whole(f.daily)}</td><td>{!f.starts ? "now" : f.starts < 168 ? f.starts_at : "after this week"}</td>
              </tr>
            ))}</tbody>
          </table></div>}
          {lit && <p className="notice"><b>{lit.fix}.</b> {dayCount(lit.days)[0].toUpperCase() + dayCount(lit.days).slice(1)} of work{lit.wait ? `, then ${lit.wait} hours until the sites are back` : ""}. {Object.entries(lit.sites).slice(0, 3).map(([n, h]) => `${n}: ${h.evidence}`).join("; ")}{Object.keys(lit.sites).length > 3 && ", and more"}.</p>}
        </section>
      </div>

      <section id="plan">
        <div className="top"><h2>Who fixes what this week</h2>
          <div className="switch" role="group" aria-label="Which plan to show">
            <button aria-pressed={shown === "best"} onClick={() => setShown("best")}><b>Best order</b><small>{whole(week.best.lost)} camera hours lost, {plural(week.best.broken, "promise")} broken</small></button>
            <button aria-pressed={shown === "tickets"} onClick={() => setShown("tickets")}><b>Oldest ticket first</b><small>{whole(week.tickets.lost)} camera hours lost, {plural(week.tickets.broken, "promise")} broken</small></button>
          </div>
        </div>
        <div className="row knobs">
          <label>Promised to customers <select value={setup.target} onChange={(x) => edit({ ...setup, target: Number(x.target.value) })}>{[...new Set([90, 93, 95, 97, 99, setup.target])].sort((a, b) => a - b).map((t) => <option key={t} value={t}>{t}% of the time watched</option>)}</select></label>
          <label>Put first <select value={setup.first} onChange={(x) => edit({ ...setup, first: x.target.value as Setup["first"] })}><option value="promises">fewest broken promises</option><option value="hours">fewest camera hours lost</option></select></label>
          <span className="hint">{busy ? "Working out the plan again" : "Change the days someone is here, and the plan changes. All times are UTC, and each day counts as 08:00 to 17:00."}</span>
        </div>
        {news && <div className="notice good" role="status"><b>{news.length ? "What your change did" : "Your change makes no difference to the repairs."}</b>{news.length > 0 && <ul>{news.map((n) => <li key={n}>{n}</li>)}</ul>}</div>}
        <Board setup={setup} week={week} plan={now} fault={fault} onFault={pickFault} onDays={(name, days) => edit({ ...setup, team: setup.team.map((e) => (e.name === name ? { ...e, days } : e)) })} />
        {shown === "best" && !now.proven && <p className="notice">There are very many ways to plan this week. This is the best one found, and a slightly better one may exist.</p>}
        {Object.entries(now.left).map(([id, why]) => <p className="notice bad" key={id}><b>Not fixed: {week.faults.find((f) => f.id === id)!.title}.</b> The reason: {why}.</p>)}
        {Object.entries(now.at_risk).map(([n, d]) => <p className="notice bad" key={n}><b>{n}</b> has a date this week, and {dayCount(d)} of it has nobody.</p>)}
      </section>

      <div className="columns">
        <section>
          <h2>Why the best order</h2>
          {week.why.length === 0 ? <p>The best order and the oldest ticket first come to the same thing this week.</p> : <>
            <p>{Math.round(less) === 0 ? "It loses as many camera hours as" : `It loses ${plural(Math.abs(less), "camera hour")} ${less > 0 ? "fewer" : "more"} than`} taking the oldest ticket first.</p>
            <ul className="reasons">
              {promiseReasons(week.best, week.tickets).map((t) => <li key={t}>{t}</li>)}
              {week.why.map((r) => { const f = week.faults.find((x) => x.id === r.fault)!; return <li key={r.fault}><b>{short(f)}</b>: back {r.back} instead of {r.instead}. {r.saved >= 0 ? `Saves ${plural(r.saved, "camera hour")}.` : <span className="red">Costs {plural(-r.saved, "camera hour")}: it waits so that the others come first.</span>}</li>; })}
            </ul></>}
          <h3>What gives way for it</h3>
          {stopped.length ? <ul className="reasons">{stopped.map(([n, d]) => <li key={n}>{n}: {dayCount(d)} less this week.</li>)}</ul> : <p>All the planned work still fits.</p>}
        </section>
        <section>
          <h2>What each customer is left with</h2>
          <div className="scroll"><table>
            <thead><tr><th>Customer</th><th className="num">Cameras</th><th className="num">Camera hours lost this week</th><th className="num">Watched, two weeks</th><th>Promise of {setup.target}%</th></tr></thead>
            <tbody>{Object.entries(now.customers).sort((a, b) => a[1].watched - b[1].watched).map(([n, c]) => (
              <tr key={n}><td>{n}</td><td className="num">{c.cams}</td><td className="num">{whole(c.lost)}</td><td className="num">{percent(c.watched)}</td><td className={c.broken ? "red" : ""}>{c.broken ? "broken" : "kept"}</td></tr>
            ))}</tbody>
          </table></div>
          <p className="hint">Two weeks are the one in the log and this one, with the plan shown above.</p>
        </section>
      </div>

      <section>
        <h2>Ready to send</h2>
        <div className="columns">
          <div><h3>To the team</h3><pre>{week.team_note}</pre><div className="row"><Copy text={week.team_note} what="team message" /></div></div>
          <div>{writeTo ? <>
            <div className="row"><h3>To the customers whose promise is broken</h3><select aria-label="Customer" value={writeTo} onChange={(x) => setCustomer(x.target.value)}>{Object.keys(week.customer_notes).map((c) => <option key={c}>{c}</option>)}</select></div>
            <pre>{week.customer_notes[writeTo]}</pre><div className="row"><Copy text={week.customer_notes[writeTo]} what="customer message" /></div>
          </> : <><h3>To the customers</h3><p>No promise is broken with the best order, so nobody needs a message.</p></>}</div>
        </div>
        <p className="hint">Both messages follow the best order.</p>
      </section>

      <Team setup={setup} onChange={edit} />

      <section>
        <h2>Read your own log</h2>
        <p>One JSON line for each site and hour, up to 30,000 lines and 31 days. Nothing is kept on the server. <a href="/api/sample-log" download>Download the sample log</a>, change it and send it back.</p>
        <textarea aria-label="Log lines" spellCheck={false} placeholder={LINE} value={text} onChange={(x) => setText(x.target.value)} />
        <div className="row">
          <button className="primary" disabled={!text.trim() || busy} onClick={() => void useLog(text)}>Read these lines</button>
          <button onClick={() => setText(LINE)}>Put in an example line</button>
          <label className="file">Open a file <input type="file" accept=".jsonl,.ndjson,.json,.log,.txt" onChange={async (x) => {
            const file = x.target.files?.[0];
            x.target.value = "";
            if (!file) return;
            if (file.size > 10_000_000) setLogError("The file is larger than 10 MB. Take the last week only.");
            else await useLog(await file.text());
          }} /></label>
        </div>
        {logError && <p className="notice bad" role="alert">{logError}</p>}
      </section>
      <footer>Log of {plural(week.lines, "line")}, {week.from.slice(0, 10)} to {week.to.slice(0, 10)}. Every site, customer and engineer in the sample is invented.{(new Date(week.to).getUTCDay() !== 1) && " This log does not end on a Monday. The plan still starts on Monday at 08:00, as if the log ended there."}</footer>
    </main>
  );
}
