import { useMemo, useState } from "react";
import { type Read, readAnswers } from "./api";
import { CallNow, RangeBar, SignedBar, scaleOf } from "./Bits";
import { readBilling, writeAnswers, writeBilling, writeTowns } from "./csv";
import { type Analysis, checkScope, splitMoney } from "./engine";
import { JOB_KEYS, JOBS, readClear } from "./jobs";
import type { Reading } from "./store";
import type { Dataset, Job, JobOrUnread, Row, Room, Rules, Scope } from "./types";
import { type Approval, CALLS, ROOMS, actionText, joined, lateLabel, monthName, note, partName, percent, readLabel, reasons, scopeText, signed, signupText, whole } from "./words";

interface Props {
  a: Analysis; d: Dataset; rules: Rules;
  readings: Record<string, Reading>; approval?: Approval;
  late: Row[] | null;
  onRead: (r: Record<string, Reading>) => void;
  onLate: () => void;
  onRows: (rows: Row[]) => { added: number; repeated: number };
  onApprove: (x: Approval | null) => void;
  onSee: () => void;
}

const PART_NAMES = {
  newBuyers: "New buyers pay for it", existing: "Businesses already paying, for the same product", otherProducts: "All other products in those towns",
  refunds: "Refunds and disputes", fees: "Card and dispute fees", running: "Cost of running the change",
} as const;
const MAX_READ = 60;

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function Detail({ a, d, rules, readings, approval, late, onRead, onLate, onRows, onApprove, onSee }: Props) {
  const { change } = d, { call } = a;
  const blocked = call.kind === "no-call";
  const toRead = !blocked && a.hasAnswers && !a.jobsOpen;
  const moved = approval && !approval.own && actionText(approval.kind, approval.scope) !== actionText(call.kind, call.scope);
  const [copied, setCopied] = useState("");
  const text = note(a, change, rules, approval);

  return (
    <section className="detail" id="detail" aria-label={change.name}>
      <div className={`call ${call.kind}`}>
        <h2>{change.name}</h2>
        <p className="verdict">{CALLS[call.kind]}{call.kind === "ship-part" && <span>: {scopeText(call.scope)}</span>}</p>
        {reasons(a, change, rules).map((r) => <p key={r}>{joined(r)}</p>)}
        <div className="buttons">
          {late && <button className="primary" onClick={onLate}>{lateLabel(late[0].date)}</button>}
          {toRead && <button className="primary" onClick={() => document.getElementById("answers")?.scrollIntoView({ behavior: "smooth", block: "center" })}>Go to the unclear answers</button>}
          {!blocked && <button className={late || toRead ? "" : "primary"} disabled={!!approval && !moved && !approval.own} onClick={() => onApprove({ kind: call.kind, scope: call.scope, value: call.value, own: false })}>{approval && !moved && !approval.own ? "Approved" : "Approve this call"}</button>}
          {approval && <button onClick={() => onApprove(null)}>Take the approval back</button>}
        </div>
        {approval && <p className="hint">You approved: {actionText(approval.kind, approval.scope)}{approval.value !== 0 && `, worth ${signed(approval.value)} a year`}.{moved && " The numbers have changed since, and so has the call."}</p>}
      </div>

      <Split a={a} blocked={blocked} />
      <Where a={a} d={d} blocked={blocked} limit={rules.unreadMax} readings={readings} onRead={onRead} onSee={onSee} />
      {!blocked && <Scopes a={a} onApprove={onApprove} />}
      <Months a={a} blocked={blocked} />
      <Checks a={a} d={d} onRows={onRows} />

      <section>
        <div className="head"><h3>Note for the team</h3>
          <button onClick={() => navigator.clipboard?.writeText(text).then(() => setCopied("Copied"), () => setCopied("Select the text to copy it")) ?? setCopied("Select the text to copy it")}>Copy the note</button>
          <span role="status" className="soft">{copied}</span></div>
        <pre className="note">{text}</pre>
      </section>
    </section>
  );
}

function Split({ a, blocked }: { a: Analysis; blocked: boolean }) {
  const rows = (Object.keys(PART_NAMES) as (keyof typeof PART_NAMES)[]).map((k) => [k, a.parts[k]] as const);
  const max = Math.max(...rows.map(([, v]) => Math.abs(v)), Math.abs(a.whole.mean));
  return (
    <section>
      <h3>From signups to money kept</h3>
      <p className="hint">The team sees {signupText(a)}. This is what a year in every town adds or takes away, change towns against holdout towns.{blocked && " The billing is incomplete, so do not use these figures yet."}</p>
      <div className="scroll"><table className={`plain ${blocked ? "faded" : ""}`}><tbody>
        {rows.filter(([k, v]) => k !== "running" || v).map(([k, v]) => <tr key={k}><th scope="row">{PART_NAMES[k]}</th><td className="wide"><SignedBar value={v} max={max} /></td></tr>)}
        <tr className="total"><th scope="row">Money kept</th><td className="wide"><SignedBar value={a.whole.mean} max={max} /></td></tr>
      </tbody></table></div>
    </section>
  );
}

function Where({ a, d, blocked, limit, readings, onRead, onSee }: { a: Analysis; d: Dataset; blocked: boolean; limit: number; readings: Record<string, Reading>; onRead: Props["onRead"]; onSee: () => void }) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Read | null>(null);
  const [error, setError] = useState("");
  const [why, setWhy] = useState<Record<string, string>>({});

  // Every wording the clear rules left over, the one with the most money behind it first.
  const unclear = useMemo(() => {
    const spend = new Map<string, number>();
    for (const r of d.rows) {
      const t = Object.hasOwn(d.answers, r.business) ? d.answers[r.business].trim() : "";
      if (r.type === "charge" && t && !readClear(t)) spend.set(t, (spend.get(t) ?? 0) + r.cents / 100);
    }
    return [...spend].sort((x, y) => y[1] - x[1]);
  }, [d]);
  const unread = unclear.filter(([t]) => !Object.hasOwn(readings, t)).map(([t]) => t);
  const batch = unread.filter((t) => !Object.hasOwn(why, t)).slice(0, MAX_READ);

  const go = async () => {
    setBusy(true); setError("");
    try {
      const r = await readAnswers(batch.map((t) => [...t].slice(0, 300).join("")));
      setResult(r);
      setWhy((w) => ({ ...w, ...Object.fromEntries(r.left.map((x) => [batch[x.id], x.why])) }));
      onRead({ ...readings, ...Object.fromEntries(r.readings.map((x) => [batch[x.id], { job: x.job, words: x.words, by: r.source }])) });
    } catch {
      setError("The answers were not read, because the server did not reply. Nothing changed. Try again, or pick the jobs yourself below.");
    } finally { setBusy(false); }
  };
  const pick = (t: string, job: string) => {
    const next = { ...readings };
    if (job) next[t] = { job: job as Job, by: "you", words: "" }; else delete next[t];
    onRead(next);
  };

  const rooms = (["room", "full"] as Room[]).map((r) => [r, a.rooms[r]] as const);
  const jobs = ([...JOB_KEYS, "unread"] as JobOrUnread[]).map((j) => [j, a.jobs[j]] as const);
  const shown = [...(a.hasRooms ? rooms : []), ...(a.jobsOpen ? jobs : [])];
  const at = scaleOf(shown.map(([, e]) => e));
  const word = { win: "Makes money", loss: "Loses money", open: "Not proven", thin: "Too few pairs" };
  const row = ([k, e]: (typeof shown)[number]) => (
    <tr key={k}><th scope="row">{partName(k)}</th><td className="wide" data-label="Money kept a year"><RangeBar e={e} at={at} /></td>
      <td><span className={`tag ${blocked || k === "unread" ? "" : e.state}`}>{blocked ? "Wait for the data" : k === "unread" ? "No call" : word[e.state]}</span></td>
      <td data-label={k === "room" || k === "full" ? undefined : "Pay again a month later, change against holdout"}>{k === "room" || k === "full" ? "" : `${percent(a.stays[k].change.stayed, a.stays[k].change.bought)} against ${percent(a.stays[k].holdout.stayed, a.stays[k].holdout.bought)}`}</td></tr>
  );

  return (
    <section>
      <h3>Where it makes money, and for whom</h3>
      <p className="hint">Each part has to pass a stricter {a.partConfidence.toFixed(0)}% range, because looking at several parts gives luck several chances.{a.jobsOpen && a.basis.runCost > 0 && " Rows by buyer are before the running cost, which is paid per town."}</p>
      {shown.length > 0 && <div className="scroll"><table className="parts stack"><thead><tr><th>Part</th><th>Money kept a year</th><th>Result</th><th>New buyers who pay again a month later, change against holdout</th></tr></thead><tbody>
        {a.hasRooms && rooms.map(row)}
        {a.jobsOpen && jobs.map(row)}
      </tbody></table></div>}
      {!a.hasRooms && <p className="hint">Give every town a value in slots_filled_before to compare towns with room and full newsletters.</p>}
      {!a.hasAnswers ? <p className="hint">Add what buyers answered at checkout to split the money by what they wanted.</p> : (
        <div className="read" id="answers">
          <h4>What buyers wanted it for</h4>
          <p>{a.jobsOpen ? "The split by buyer is open." : <b>The split by buyer is shut.</b>} Buyers whose checkout answer is unclear bring in {(a.unreadShare * 100).toFixed(0)}% of the money. {a.jobsOpen ? "The split closes above" : "The split opens at"} {limit}%, a limit you can change in the house rules.</p>
          {batch.length > 0 && <><button className="primary" disabled={busy} onClick={go}>{busy ? "Reading…" : readLabel(batch.length)}</button>
            <p className="hint">Sends only the wording of these answers to the reader on the server. Names, towns and money stay in this browser.</p></>}
          {error && <p role="alert" className="problem">{error}</p>}
          {result && <p role="status" className="notice">{result.source === "model" ? `Read by a language model (${result.label}).` : `Read by plain wording rules, not by a model. ${result.note}.`} {result.readings.length} read, {result.left.length} left to you.</p>}
          {Object.keys(readings).length > 0 && <CallNow name={d.change.name} a={a} onSee={onSee} />}
          {unclear.length > 0 && <details open={result !== null}><summary>Check or change the unclear answers ({unclear.length})</summary>
            <div className="scroll"><table className="answers stack"><thead><tr><th>Answer at checkout</th><th>Job</th><th>Read by</th></tr></thead><tbody>
              {unclear.slice(0, 200).map(([t]) => { const r = Object.hasOwn(readings, t) ? readings[t] : undefined; return (
                <tr key={t}><th scope="row">{t}</th>
                  <td><select aria-label={`Job for: ${t}`} value={r?.job ?? ""} onChange={(e) => pick(t, e.target.value)}><option value="">Not clear</option>{JOB_KEYS.map((j) => <option key={j} value={j}>{JOBS[j].name}</option>)}</select></td>
                  <td>{!r ? why[t] ?? "" : r.by === "you" ? "You" : `${r.by === "model" ? "Model" : "Wording rules"}: “${r.words}”`}</td></tr>); })}
            </tbody></table></div></details>}
        </div>)}
    </section>
  );
}

function Scopes({ a, onApprove }: { a: Analysis; onApprove: Props["onApprove"] }) {
  const [towns, setTowns] = useState<Scope["towns"]>(a.call.scope.towns);
  const [out, setOut] = useState<JobOrUnread[]>([]);
  const all: JobOrUnread[] = [...JOB_KEYS, "unread"];
  const left = a.jobsOpen ? all.filter((j) => !out.includes(j)) : all;
  const scope: Scope = { towns, jobs: left.length === all.length ? "all" : left };
  const e = checkScope(a, scope), split = splitMoney(a, scope), desk = a.call.scope;
  const verdict = e.state === "thin" ? "Too few pairs, or nobody left to sell to." : e.state === "win" ? "Proven to make money." : e.state === "loss" ? "Proven to lose money." : "Not proven either way.";
  return (
    <section>
      <h3>Try your own rollout</h3>
      <div className="choices">
        <fieldset><legend>Towns</legend>{(["all", "room", "full"] as const).map((t) => <label key={t}><input type="radio" name="towns" checked={towns === t} disabled={t !== "all" && !a.hasRooms} onChange={() => setTowns(t)} /> {t === "all" ? "All towns" : ROOMS[t]}</label>)}</fieldset>
        <fieldset disabled={!a.jobsOpen}><legend>Offer it to{!a.jobsOpen && " (opens when enough answers are read)"}</legend>{all.map((j) => <label key={j}><input type="checkbox" checked={left.includes(j)} onChange={() => setOut((o) => (o.includes(j) ? o.filter((x) => x !== j) : [...o, j]))} /> {partName(j)}</label>)}</fieldset>
      </div>
      <p className="outcome" role="status"><RangeBar e={e} at={scaleOf([e, a.whole])} /> <b>{verdict}</b> {e.state !== "thin" && <>New buyers {signed(split.newBuyers)}, businesses already paying {signed(split.existing)}, other products {signed(split.otherProducts)}.</>}</p>
      <button disabled={e.state === "thin"} onClick={() => onApprove({ kind: scope.towns === "all" && scope.jobs === "all" ? "ship" : "ship-part", scope, value: e.mean, own: actionText("ship-part", scope) !== actionText(a.call.kind, desk) })}>Approve my rollout</button>
    </section>
  );
}

function Months({ a, blocked }: { a: Analysis; blocked: boolean }) {
  const buyers = Math.max(...a.months.map((m) => Math.abs(m.buyers))), cash = Math.max(...a.months.map((m) => Math.abs(m.money)));
  if (!a.months.length) return null;
  return (
    <section>
      <h3>Month by month</h3>
      <p className="hint">Difference from the holdout, scaled to every town. The yearly figure counts these months once and repeats the last one for the rest of the year.</p>
      <div className="scroll"><table className={`months ${blocked ? "faded" : ""}`}><thead><tr><th>Month</th><th>New buyers</th><th>Money kept</th></tr></thead><tbody>
        {a.months.map((m) => <tr key={m.month}><th scope="row">{monthName(m.month)}</th><td><SignedBar value={m.buyers} max={buyers} text={`${m.buyers < 0 ? "−" : "+"}${whole(Math.abs(m.buyers))}`} /></td><td><SignedBar value={m.money} max={cash} /></td></tr>)}
      </tbody></table></div>
    </section>
  );
}

function Checks({ a, d, onRows }: { a: Analysis; d: Dataset; onRows: Props["onRows"] }) {
  const [message, setMessage] = useState<string[]>([]);
  const add = async (file: File | undefined) => {
    if (!file) return;
    const { rows, errors } = readBilling(await file.text(), new Set(d.towns.map((t) => t.town)));
    if (errors.length) return setMessage([...errors, "Nothing was added."]);
    try {
      const r = onRows(rows);
      setMessage([`${whole(r.added)} rows added, ${whole(r.repeated)} were already there and are counted once.`]);
    } catch (e) { setMessage([(e as Error).message]); }
  };
  return (
    <section>
      <h3>Can the billing be trusted?</h3>
      {a.faults.length ? <ul className="faults">{a.faults.map((f) => <li key={f.text}><b>{f.blocks ? "Stops the call." : "Handled."}</b> {f.text}</li>)}</ul> : <p>No missing refunds, no leaked offer, no half month found.</p>}
      <p className="hint">{whole(d.rows.length)} billing rows from {d.towns.length} towns, {a.whole.pairs} pairs used. Fees and refunds are taken off.</p>
      <div className="buttons">
        <label className="file">Add a late billing file<input type="file" accept=".csv,text/csv" onChange={(e) => { void add(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={() => download("towns.csv", writeTowns(d))}>Download towns.csv</button>
        <button onClick={() => download("billing.csv", writeBilling(d))}>Download billing.csv</button>
        <button onClick={() => download("answers.csv", writeAnswers(d))}>Download answers.csv</button>
      </div>
      {message.length > 0 && <div role="status" className="notice">{message.map((m) => <p key={m}>{m}</p>)}</div>}
    </section>
  );
}

