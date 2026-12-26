import { useEffect, useRef, useState } from "react";
import { bringBack, call, keep, kept, Refused, step, type Action, type Claim, type Decision, type Desk, type Field, type Own, type Suggestion } from "./api";
import { count, dollars, limit, NAMES, next, ORDER, sorted, stamp, title, when } from "./view";

const FIELDS: Record<Field, string> = { member_id: "Member ID", member_dob: "Subscriber's date of birth", dx: "Diagnosis code", relation: "Patient is", cpt: "Procedure code" };
const KINDS: Record<string, string> = { "837": "claims sent", "999": "file receipt", "277CA": "claim answers", lookup: "file lookup" };
const LINES = { lost_reply: "The file arrives, the reply is lost", lost_file: "The file is lost on the way", answers: "The file arrives, the reply comes back" };
const message = (e: unknown) => (e instanceof Refused ? e.message : "Something went wrong on this page. Reload it and try again.");

async function open(): Promise<Desk> {
  const old = kept();
  if (!old) return call<Desk>("/api/desks", {});
  try {
    return await call<Desk>(`/api/desks/${old.id}`);
  } catch (e) {
    if (!(e instanceof Refused) || e.status !== 404) throw e;
    return bringBack(old).catch(() => call<Desk>("/api/desks", {}));
  }
}

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [shown, setShown] = useState<Action>("ask");
  const [chosen, setChosen] = useState<string[]>([]);
  const [line, setLine] = useState<keyof typeof LINES>("lost_reply");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [said, setSaid] = useState("");
  const [stick, setStick] = useState(false); // a change far down the list still shows its answer
  const running = useRef(false);

  const take = (d: Desk) => { keep(d); setDesk(d); };
  async function run(job: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError("");
    try { await job(); } catch (e) { setError(message(e)); } finally { running.current = false; setBusy(false); }
  }
  const move = (path: string, body: unknown, stay = "") => run(async () => {
    setStick(!!stay);
    setSaid("");
    const { data } = await step<Desk>(desk!, path, body);
    take(data);
    const now = data.claims.find((c) => c.id === stay);
    setSaid((data.log.at(-1)?.text ?? "") + (now ? ` It is now under "${NAMES[now.decision.action].name}".` : ""));
    if (!stay) { setShown(next(data.claims)); setChosen([]); }
  });
  const load = (fresh: boolean) => run(async () => {
    const d = await (fresh ? call<Desk>("/api/desks", {}) : open());
    take(d);
    setStick(false);
    setShown(next(d.claims));
    setChosen([]);
    setSaid(fresh ? "The sample data is back as it was." : d.log.at(-1)?.text ?? "");
  });
  useEffect(() => { void load(false); }, []);

  if (!desk) return <main><h1>Claim resend safety desk</h1>{error ? <><p className="error" role="alert">{error}</p><button onClick={() => load(false)}>Try again</button></> : <p>Loading the claims…</p>}</main>;

  const has = (...a: Action[]) => desk.claims.filter((c) => a.includes(c.decision.action));
  const safe = has("send", "correct");
  const picked = chosen.filter((id) => safe.some((c) => c.id === id));
  const lead = has("ask").length ? "ask" : safe.length ? "send" : has("wait").length ? "clock" : "";
  const rows = sorted(desk.claims, shown);
  const bulk = shown === "send" || shown === "correct";

  return (
    <main>
      <header>
        <p className="kicker">Claim resend safety desk · Hillview Clinic (invented) · it is {when(desk.now)}</p>
        <button className="quiet" disabled={busy} onClick={() => load(true)}>Reset sample data</button>
      </header>
      <h1>{title(desk.claims)}</h1>
      <p className="lead">For a clinic's billing office. The line to the clearinghouse dropped while claim files were going out. A claim sent twice is a duplicate, and one sent too late misses the filing limit. This desk reads the files that went out and came back, and says for each claim if it may go again. Follow the filled button, starting with <b>Ask the clearinghouse</b>.</p>
      <section className="steps" aria-label="Next step">
        <div className="actions">
          <button className={lead === "ask" ? "" : "quiet"} disabled={busy} onClick={() => move("/ask", {})}>Ask the clearinghouse</button>
          <button className={lead === "send" ? "" : "quiet"} disabled={busy} onClick={() => move("/send", { line, ids: picked.length ? picked : null })}>{picked.length ? `Send the ${picked.length} chosen` : safe.length ? `Send the ${safe.length} safe ones` : "Send the safe ones"}</button>
          <button className={lead === "clock" ? "" : "quiet"} disabled={busy} onClick={() => move("/clock", { hours: 4 })}>Move the clock on 4 hours</button>
        </div>
        <label className="line">When I send, simulate: <select value={line} onChange={(e) => setLine(e.target.value as keyof typeof LINES)}>{Object.entries(LINES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <p className="hint">The clearinghouse and the payers are simulated on this server. Nothing leaves it.</p>
      </section>
      <div className={stick ? "stick" : ""}>
        <div role="status">{said && <p className="said">{said}</p>}</div>
        {error && <p className="said error" role="alert">{error}</p>}
      </div>

      <section aria-label="Claims">
        <div className="chips">
          {ORDER.map((a) => { const r = has(a); return <button key={a} className={`chip ${a}`} aria-pressed={shown === a} disabled={!r.length && shown !== a} onClick={() => { setShown(a); setChosen([]); }}><b>{r.length}</b> {NAMES[a].name}<small>{dollars(r)}</small></button>; })}
        </div>
        <h2>{NAMES[shown].name}</h2>
        <p className="hint">{NAMES[shown].hint} Nearest filing limit first.</p>
        {bulk && rows.length > 0 && <label className="all"><input type="checkbox" checked={rows.every((r) => chosen.includes(r.id))} onChange={(e) => setChosen(e.target.checked ? rows.map((r) => r.id) : [])} /> Choose all {rows.length}</label>}
        {rows.length === 0 && <p>No claim is in this group now.</p>}
        <ul className="claims">
          {rows.map((c) => (
            <li key={c.id}>
              {bulk && <input type="checkbox" aria-label={`Choose ${c.id}`} checked={chosen.includes(c.id)} onChange={(e) => setChosen(e.target.checked ? [...chosen, c.id] : chosen.filter((x) => x !== c.id))} />}
              <details>
                <summary><Head id={c.id} who={c.patient} payer={c.payer} charge={c.charge} decision={c.decision} /></summary>
                <History decision={c.decision} />
                {shown === "fix" || shown === "person" || bulk ? <Fix key={c.decision.why} claim={c} desk={desk} busy={busy} change={(field, value) => move(`/claims/${c.id}`, { field, value }, c.id)} found={setDesk} /> : null}
              </details>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2>What happened</h2>
        {desk.log.length === 0 && <p className="hint">Nothing yet. Four files went out before you came: the first was answered, the others were not.</p>}
        <ol className="log">{[...desk.log].reverse().map((l, i) => <li key={desk.log.length - i}><time>{when(l.at)}</time> {l.text}</li>)}</ol>
        <details>
          <summary>The {desk.files.length} files behind it</summary>
          {[...desk.files].sort((a, b) => b.at.localeCompare(a.at) || b.seq - a.seq).map((f) => (
            <details key={f.seq} className="file"><summary>{f.kind === "lookup" ? "Lookup" : f.kind} for {f.control}, {KINDS[f.kind]}, {when(f.at)}</summary><pre tabIndex={0}>{f.body}</pre></details>
          ))}
        </details>
      </section>
      <OwnFiles sample={desk.files.map((f) => f.body.trim()).join("\n")} now={desk.now} />
    </main>
  );
}

function Head({ id, who, payer, charge, decision }: { id: string; who: string; payer: string; charge: string; decision: Decision }) {
  const l = limit(decision);
  return (
    <span className="head">
      <span className="top"><b>{id}</b> <span>{who}</span> <span className="soft">{payer}</span> <span className="money">${Number(charge).toFixed(2)}</span> {decision.action !== "done" && <span className={l.near ? "near" : "soft"}>{l.text}</span>}</span>
      <span className="why">{decision.why}</span>
    </span>
  );
}

function History({ decision: d }: { decision: Decision }) {
  return (
    <div className="history">
      {d.steps.length === 0 && <p>It has not been in any file yet.</p>}
      <ol>{d.steps.map((s, i) => <li key={i}>{when(s.at)}: sent in file {s.control} as {s.frequency === "7" ? "a correction (frequency 7)" : s.frequency === "8" ? "a void (frequency 8)" : "a new claim (frequency 1)"}. {s.text}</li>)}</ol>
      {d.due && <p>Filing limit: {d.due}.</p>}
    </div>
  );
}

function Fix({ claim, desk, busy, change, found }: { claim: Claim; desk: Desk; busy: boolean; change: (f: Field, v: string) => void; found: (d: Desk) => void }) {
  const records = Object.entries(claim.evidence) as [Field, string][];
  const [tip, setTip] = useState<Suggestion | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [field, setField] = useState<Field>(records.find(([k, v]) => v !== claim[k])?.[0] ?? "member_id");
  const [value, setValue] = useState(claim[field]);
  async function ask() {
    setAsking(true);
    setError("");
    try {
      const r = await step<Suggestion>(desk, `/claims/${claim.id}/suggest`, {});
      setTip(r.data);
      if (r.desk !== desk) { keep(r.desk); found(r.desk); }
    } catch (e) { setError(message(e)); } finally { setAsking(false); }
  }
  return (
    <div className="repair">
      {claim.decision.action === "fix" && <>
        <div className="scroll"><table><thead><tr><th>Field</th><th>On the claim</th><th>In the clinic's records</th></tr></thead>
          <tbody>{records.map(([k, v]) => <tr key={k} className={v !== claim[k] ? "differs" : ""}><td>{FIELDS[k]}</td><td>{claim[k]}</td><td>{v} <span className="soft">({desk.sources[k]})</span></td></tr>)}</tbody></table></div>
        <button disabled={asking || busy} onClick={ask}>{asking ? "Reading the rejection…" : "Suggest a fix"}</button>
      </>}
      {tip && <div className="tip">
        <p>{tip.field ? <><b>{FIELDS[tip.field]}: {claim[tip.field]} → {tip.value}</b> {tip.reason}</> : tip.reason}</p>
        <p className="hint">{tip.note}</p>
        {tip.field && <button disabled={busy} onClick={() => change(tip.field as Field, tip.value)}>Apply this fix</button>}
      </div>}
      {error && <p className="error" role="alert">{error}</p>}
      <form onSubmit={(e) => { e.preventDefault(); change(field, value); }}>
        <label>Change by hand <select value={field} onChange={(e) => { const f = e.target.value as Field; setField(f); setValue(claim[f]); }}>{Object.entries(FIELDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        {field === "relation"
          ? <select aria-label="New value" value={value} onChange={(e) => setValue(e.target.value)}><option value="self">self</option><option value="dependent">dependent</option></select>
          : <input aria-label="New value" value={value} maxLength={40} onChange={(e) => setValue(e.target.value)} />}
        <button className="quiet" disabled={busy || value.trim() === claim[field]}>Save</button>
      </form>
    </div>
  );
}

function OwnFiles({ sample, now }: { sample: string; now: string }) {
  const [text, setText] = useState("");
  const [at, setAt] = useState(now.replace("T", " "));
  const [days, setDays] = useState("90");
  const [got, setGot] = useState<Own | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function check() {
    setGot(null);
    setError("");
    const t = stamp(at);
    if (!t) return setError("Give the date and time as in 2026-03-09 08:00.");
    if (!/^\d{1,4}$/.test(days.trim())) return setError("Give the filing limit in whole days.");
    setBusy(true);
    try { setGot(await call<Own>("/api/own", { text, now: t, limit_days: Number(days) })); } catch (e) { setError(message(e)); } finally { setBusy(false); }
  }
  return (
    <section>
      <h2>Check your own files</h2>
      <p className="hint">Paste the 837 files that went out and the 999, TA1 and 277CA files that came back, one after another. If the clearinghouse says that it has no such file, add a line like <code>LOOKUP 000000103 NOT FOUND 2026-03-09 08:00</code>. The text is checked and not stored. Do not paste real patient data into a public demo.</p>
      <label>Files<textarea className="mono" rows={8} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder="ISA*00*          *00*  …" /></label>
      <div className="two">
        <label>Date and time now <input value={at} onChange={(e) => setAt(e.target.value)} /></label>
        <label>Filing limit in days <input className="short" inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value)} /></label>
      </div>
      <div className="actions">
        <button disabled={busy || !text.trim()} onClick={check}>Check these files</button>
        <button className="quiet" onClick={() => { setText(sample); setAt(now.replace("T", " ")); setGot(null); setError(""); }}>Put in the files of this desk</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {got && <div role="status">
        <p><b>{count(got.claims.length, "claim")} in {count(got.files, "file")}: {ORDER.filter((a) => got.claims.some((c) => c.decision.action === a)).map((a) => `${got.claims.filter((c) => c.decision.action === a).length} ${NAMES[a].name.toLowerCase()}`).join(", ")}.</b>{got.loose > 0 && ` ${count(got.loose, "answer")} for claims that are in no 837 here.`}</p>
        {ORDER.map((a) => ({ a, rows: sorted(got.claims, a) })).filter((g) => g.rows.length).map(({ a, rows }) => (
          <details key={a}><summary>{NAMES[a].name}: {rows.length} ({dollars(rows)})</summary>
            <ul className="claims">{rows.map((c) => <li key={c.id}><Head id={c.id} who={c.patient} payer={c.payer} charge={c.charge} decision={c.decision} /></li>)}</ul></details>
        ))}
      </div>}
    </section>
  );
}
