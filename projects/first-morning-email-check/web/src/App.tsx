import { useCallback, useEffect, useRef, useState } from "react";
import { columns, decode, isOpen, labelOf, notes, onlySome } from "./logic";
import type { Answers, Email, Files, Point, Result, Seller, StageAnswer, Total } from "./types";

type Work = { files: Files; today: string; answers: Answers; sample: "first" | "later" | "own" };
const KEPT = "first-morning-email-check";
const ABOUT: Record<string, string> = {
  users: "CRM users: user_id, name, email, active, market", mailboxes: "Mailboxes: address, name, aliases",
  accounts: "Accounts: account_id, name, website, market, owner_id", contacts: "Contacts: contact_id, account_id, name, email",
  deals: "Deals: deal_id, account_id, name, amount, stage, close_date, created_date, owner_id, next_step",
  messages: "Sent mail: mailbox, contact_email, date", report: "The customer's own pipeline report: owner_id, open_deals, open_amount",
};

/** Refused means the server read the files and found a fault in them, so asking again does not help. */
class Fault extends Error { constructor(text: string, readonly refused = false) { super(text); } }

async function call<T>(path: string, body?: unknown): Promise<T> {
  const answer = await fetch(path, { signal: AbortSignal.timeout(60_000), ...(body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {}) })
    .catch(() => { throw new Fault("The server cannot be reached. Your answers are kept in this tab; try again."); });
  const data = await answer.json().catch(() => null);
  if (!answer.ok || !data) throw new Fault(data?.error ?? "The server gave no answer. Your answers are kept in this tab; try again.", answer.status === 422 || answer.status === 413);
  return data as T;
}
const check = (w: Work) => call<Result>("/api/check", { files: w.files, today: w.today, answers: w.answers });

function load(): Work | null {
  try { return JSON.parse(sessionStorage.getItem(KEPT) ?? "null"); } catch { return null; }
}
function keep(w: Work) {
  try { sessionStorage.setItem(KEPT, JSON.stringify(w)); } catch { /* a full store only means a reload starts afresh */ }
}

const day = (iso: string) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", timeZone: "UTC" });
const money = (n: number | null) => n === null ? "none" : `$${n.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export default function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [view, setView] = useState<{ point?: string; seller?: string }>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [ownError, setOwnError] = useState(false);
  const [said, setSaid] = useState("");
  const [refused, setRefused] = useState(false);
  const main = useRef<HTMLDivElement>(null);
  const asked = useRef(0);
  const settledAt = useRef(0);

  /** Shows new work only once the server has checked it, so a bad file never replaces a good one. */
  const go = useCallback(async (w: Work, say: (r: Result) => string, next: (r: Result) => { point?: string; seller?: string }) => {
    const mine = ++asked.current;
    setBusy(true); setOwnError(w.sample === "own");
    try {
      const r = await check(w);
      if (mine !== asked.current) return false;
      const clean = { ...w, answers: Object.fromEntries(Object.entries(w.answers).filter(([id]) => !r.dropped.includes(id))) };
      setWork(clean); keep(clean); setResult(r); setView(next(r)); setSaid(say(r)); setError("");
      return true;
    } catch (e) {
      if (mine === asked.current) { setError((e as Error).message); setRefused(e instanceof Fault && e.refused); }
      return false;
    } finally {
      if (mine === asked.current) setBusy(false);
    }
  }, []);

  const first = (r: Result) => {
    const open = r.points.find(isOpen);
    return open ? { point: open.id } : { seller: (r.sellers.find((s) => !s.ready) ?? r.sellers[0])?.id };
  };
  const sample = useCallback(async (later: boolean, answers: Answers = {}) => {
    try {
      const s = await call<{ files: Files; today: string }>(`/api/sample?later=${later}`);
      await go({ ...s, answers, sample: later ? "later" : "first" }, (r) => later
        ? `The next day's export is in. ${count(Object.keys(answers).length - r.dropped.length, "answer")} still hold, ${count(r.points.filter(isOpen).length, "question")} new.`
        : "", first);
    } catch (e) { setOwnError(false); setError((e as Error).message); }
  }, [go]);

  useEffect(() => {
    const kept = load();
    if (kept) go(kept, () => "", first); else sample(false);
  }, [go, sample]);
  // Kept work the server does not accept makes way for the sample. If the server is only away, the work stays.
  useEffect(() => { if (refused && !result) { setRefused(false); sample(false); } }, [refused, result, sample]);

  if (!result || !work) return <main className="wait"><h1>First morning email check</h1><p role="status">{error || "Reading the exports."}</p>
    {error && <button className="main" onClick={() => location.reload()}>Try again</button>}</main>;

  const ready = result.sellers.filter((s) => s.ready).length;
  const open = result.points.filter(isOpen);
  const answer = (p: Point, value: string | null) => {
    // A second quick click must not land on the question that has just moved into this place.
    if (busy || Date.now() - settledAt.current < 400) return;
    const answers = { ...work.answers };
    if (value === null) delete answers[p.id]; else answers[p.id] = value;
    go({ ...work, answers }, (r) => {
      const now = r.sellers.filter((s) => s.ready).length;
      const who = r.sellers.filter((s) => s.ready && !result.sellers.find((x) => x.id === s.id)?.ready).map((s) => s.name);
      const stuck = r.sellers.filter((s) => s.problem);
      return `${value === null ? "Taken back" : `Saved: ${labelOf(p, value)}`}. ${who.length ? `${who.join(" and ")} can get the email now. ` : ""}`
        + (stuck.length ? `Held back: ${stuck.map((s) => s.name).join(", ")}. ${stuck[0].problem}` : `${now} of ${r.sellers.length} are ready.`);
    }, (r) => value === null || r.sellers.some((s) => s.problem) ? { point: p.id } : first(r))
      .then(() => { settledAt.current = Date.now(); toTop(); });
  };
  const toTop = () => requestAnimationFrame(() => {  // once the new text is on the page, or it would push itself out of view
    if (main.current && main.current.getBoundingClientRect().top < 0) main.current.scrollIntoView();
  });
  const show = (next: { point?: string; seller?: string }) => { setView(next); setSaid(""); toTop(); };
  const waiting = result.sellers.some((s) => s.waits_for.length);
  const stuck = result.sellers.some((s) => s.problem);
  const point = result.points.find((p) => p.id === view.point);
  const seller = result.sellers.find((s) => s.id === view.seller);

  return <>
    <header>
      <span className="name">First morning email check</span>
      <button onClick={() => { sessionStorage.removeItem(KEPT); setSaid(""); sample(false); }}>Reset sample data</button>
    </header>
    <main aria-busy={busy}>
      <h1>{ready} of {result.sellers.length} sellers can get their first morning email</h1>
      <p className="lead">{waiting
        ? <>For the person who sets up a new customer. Each seller should get a morning email about their own deals, but the customer's
          CRM and mail exports leave {count(open.length, "question")} open. Compare the emails below and pick the right answer.</>
        : open.length && !stuck ? `${count(open.length, "question")} still open, but no answer changes an email.`
        : ready === result.sellers.length ? "Every question is answered and every pipeline matches the customer's own report."
          : "The answers are in, but something still does not fit. Open a seller who is held back to see what."}</p>
      <div className="desk">
        <div ref={main} className="sheet">
          <p className={stuck ? "said stuck" : "said"} role="status">{said}</p>
          {error && !ownError && <p className="error" role="alert">{error}</p>}
          {point && <Question key={point.id} p={point} work={work} busy={busy} answer={(v) => answer(point, v)} />}
          {seller && <OneSeller s={seller} today={result.today} points={result.points} show={(id) => show({ point: id })} />}
          {!open.length && work.sample === "first" && ready === result.sellers.length && <div className="next">
            <p>Tomorrow the customer sends some files again. Your answers should hold, and only what is new should come up.</p>
            <button className="main" onClick={() => sample(true, work.answers)}>Load the next day's export</button></div>}
        </div>
        <nav aria-label="Questions and sellers">
          <h2>Questions</h2>
          <ol>{result.points.map((p) => <li key={p.id}><button className={`row ${view.point === p.id ? "on" : ""}`} onClick={() => show({ point: p.id })}>
            <b>{p.title}</b>
            <small>{isOpen(p) ? p.sellers.length ? `Holds back ${count(p.sellers.length, "seller")}` : "Changes no email" : `Answered: ${labelOf(p, p.answer)}`}</small>
          </button></li>)}</ol>
          <h2>Sellers</h2>
          <ul>{result.sellers.map((s) => <li key={s.id}><button className={`row ${view.seller === s.id ? "on" : ""} ${s.ready ? "ok" : ""}`} onClick={() => show({ seller: s.id })}>
            <b>{s.name}</b> <small>{s.ready ? "Ready" : s.problem ? "Held back" : `Waits for ${count(s.waits_for.length, "answer")}`}</small>
          </button></li>)}</ul>
        </nav>
        <div className="under">
          <Totals totals={result.totals} open={open.length} />
          <section><h2>Settled without asking</h2>
            {result.settled.length ? <ul className="plain">{result.settled.map((s) => <li key={s.id}>{s.text}</li>)}</ul> : <p>Nothing in these files.</p>}</section>
        </div>
      </div>

      <Notes text={notes(result)} />
      <Own work={work} counts={result.counts} busy={busy} error={ownError ? error : ""} use={(w, what) => go({ ...w, sample: "own" },
        (r) => `${what} ${count(r.points.filter(isOpen).length, "question")} open.${r.dropped.length ? ` ${count(r.dropped.length, "answer")} no longer fit and were dropped.` : ""}`, first)} />
      <footer>All companies, people and deals in the sample are invented. Files and answers stay in this browser tab. The server checks them and keeps nothing. Amounts are in dollars.</footer>
    </main>
  </>;
}

/** Lets a long address break after the @ and nowhere else, if there is room. */
const address = (text: string) => text.split("@").flatMap((part, i) => i ? ["@", <wbr key={i} />, part] : [part]);

function Mail({ email, marked }: { email: Email; marked?: Set<string> }) {
  const line = (text: string) => <li key={text} className={marked?.has(text) ? "only" : ""}>{text}</li>;
  return <div className="mail">
    <p className="to">To: {email.to ? address(email.to) : <b>no mailbox</b>}</p>
    <p>Good morning {email.seller.split(" ")[0]},</p>
    {email.lines.length ? <ul>{email.lines.map(line)}</ul> : <p>Nothing needs you today.</p>}
    {email.notes.length > 0 && <ul className="notes">{email.notes.map(line)}</ul>}
  </div>;
}

function Question({ p, work, busy, answer }: { p: Point; work: Work; busy: boolean; answer: (value: string | null) => void }) {
  const [stage, setStage] = useState<StageAnswer | null>(null);
  const [asking, setAsking] = useState(false);
  const [fault, setFault] = useState("");
  const cols = columns(p);
  const marked = onlySome(cols);
  const others = p.options.filter((o) => !o.likely && o.value !== p.answer);
  const isStage = p.id.startsWith("stage:");
  const suggestion = stage ? stage.value : p.suggestion;
  const ask = async () => {
    setAsking(true); setFault("");
    try { setStage(await call<StageAnswer>("/api/stage", { files: work.files, today: work.today, stage: p.id.slice(6) })); }
    catch (e) { setFault((e as Error).message); }
    setAsking(false);
  };
  return <article>
    <h2>{p.title}</h2>
    <p>{p.why}</p>
    <ul className="plain">{p.evidence.map((e) => <li key={e}>{e}</li>)}</ul>
    <p className="reason"><b>{suggestion ? `Suggestion: ${labelOf(p, suggestion)}.` : "No suggestion."}</b> {stage ? stage.why : p.reason || "The files do not say. Ask the customer."}
      {isStage && <span className="source"> {stage ? stage.note : "From the rules."} {!stage && <button className="link" disabled={asking} onClick={ask}>{asking ? "Asking" : "Ask a language model too"}</button>}</span>}</p>
    {fault && <p className="error" role="alert">{fault}</p>}
    {p.sellers.length > 0 && <p className="who">{cols[0].email?.seller}'s email under each answer{p.sellers.length > 1 && `. It also changes the email or the total of ${p.sellers.filter((s) => s.name !== cols[0].email?.seller).map((s) => s.name).join(", ")}`}.</p>}
    <div className="cols">{cols.map((c) => <section key={c.options[0].value} className={c.options.some((o) => o.value === (p.answer ?? suggestion)) ? "col pick" : "col"}>
      <h3>{address(c.options.map((o) => o.label).join(" / "))}</h3>
      {c.options[0].value === "none" && p.id.startsWith("mailbox:") ? <p>No email goes out to {c.email?.seller ?? "this seller"}.</p>
        : c.email && p.sellers.length > 0 && <Mail email={c.email} marked={marked} />}
      {c.options[0].clash && <p className="breaks">This is the mailbox of {c.options[0].clash}, who would read these deals.</p>}
      {c.options[0].breaks.length > 0 ? <p className="breaks">Does not match the customer's report for {c.options[0].breaks.join(", ")}.</p>
        : isStage || p.id.startsWith("amount:") ? <p className="fits">Matches the customer's report.</p> : null}
      <div className="acts">{c.options.map((o) => o.value === p.answer
        ? <button key={o.value} disabled={busy} onClick={() => answer(null)}>Take this back</button>
        : <button key={o.value} disabled={busy} className={o.value === suggestion && !p.answer ? "main" : ""} onClick={() => answer(o.value)}>
          {o.value === suggestion ? "Use the suggestion" : c.options.length > 1 ? `Choose: ${o.label}` : "Choose this"}</button>)}</div>
    </section>)}</div>
    {others.length > 0 && <label className="others">Another answer: <select value="" disabled={busy} onChange={(e) => e.target.value && answer(e.target.value)}>
      <option value="">choose</option>{others.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select></label>}
  </article>;
}

function OneSeller({ s, today, points, show }: { s: Seller; today: string; points: Point[]; show: (id: string) => void }) {
  return <article>
    <h2>{s.name}, {s.market}</h2>
    <p>{s.ready ? `This email can go out on ${day(today)}.` : s.problem || "This is what a plain import would send. It waits for:"}</p>
    {!s.ready && s.waits_for.length > 0 && <ul className="plain">{s.waits_for.map((id) => <li key={id}><button className="link" onClick={() => show(id)}>{points.find((p) => p.id === id)?.title}</button></li>)}</ul>}
    <div className="cols"><section className={s.ready ? "col pick" : "col"}><Mail email={{ seller: s.name, to: s.to, lines: s.lines.map((l) => l.text), notes: s.notes }} /></section></div>
  </article>;
}

function Totals({ totals, open }: { totals: Total[]; open: number }) {
  const off = totals.filter((t) => !t.ok).length;
  return <section><h2>Did the import come through complete?</h2>
    <p>Open deals after the import, next to the customer's own pipeline report. {off
      ? `${count(off, "line")} ${off === 1 ? "does" : "do"} not match${open ? " yet, with open questions read the way a plain import would" : ""}.` : "Every line matches."}</p>
    <div className="scroll"><table><thead><tr><th>Owner in the CRM</th><th>Import</th><th>Report</th><th></th></tr></thead>
      <tbody>{totals.map((t) => <tr key={t.owner_id} className={t.ok ? "" : "off"}><td>{t.name}</td><td>{count(t.deals, "deal")}, {money(t.amount)}</td>
        <td>{t.report_amount === null ? "no line" : `${count(t.report_deals ?? 0, "deal")}, ${money(t.report_amount)}`}</td><td>{t.ok ? "matches" : "differs"}</td></tr>)}</tbody></table></div></section>;
}

function Notes({ text }: { text: string }) {
  const [done, setDone] = useState("");
  return <section><h2>Install notes</h2>
    <p>What was decided and why, and what to ask the customer. Paste it into the ticket or an email.</p>
    <button onClick={() => navigator.clipboard.writeText(text).then(() => setDone("Copied."), () => setDone("The browser does not allow copying. Select the text below."))}>Copy the notes</button> <span role="status">{done}</span>
    <pre>{text}</pre></section>;
}

function Own({ work, counts, busy, error, use }: { error: string; work: Work; counts: Record<string, number>; busy: boolean; use: (w: Work, what: string) => Promise<boolean> }) {
  const [kind, setKind] = useState("deals");
  const [draft, setDraft] = useState<Files>({});
  const [today, setToday] = useState(work.today);
  const [fault, setFault] = useState("");
  // Edits stay until files are taken over, so several files that belong together can be pasted one after the other.
  useEffect(() => { setDraft({}); setToday(work.today); setFault(""); }, [work.files, work.today]);
  const text = draft[kind] ?? work.files[kind];
  const edited = Object.keys(draft).filter((k) => draft[k] !== work.files[k]);
  const run = (files: Files, names: string[]) => use({ ...work, today, files }, names.length ? `Read ${names.join(", ")}.` : "Checked again.")
    .then((ok) => { if (ok) scrollTo({ top: 0 }); });
  const several = async (list: FileList | null) => {
    if (!list?.length) return;
    const files = { ...work.files, ...draft };
    const used: string[] = [];
    for (const f of Array.from(list)) {
      const name = Object.keys(ABOUT).find((k) => f.name.toLowerCase().includes(k)) ?? (list.length === 1 ? kind : "");
      if (!name) { setFault(`${f.name}: put one of these words in the file name: ${Object.keys(ABOUT).join(", ")}.`); return; }
      if (used.includes(name)) { setFault(`Two of these files were taken for ${name}. Rename one so that its name says what it holds.`); return; }
      files[name] = decode(await f.arrayBuffer()); used.push(name);
    }
    setFault("");
    run(files, [...new Set([...edited, ...used])]);
  };
  return <section id="own"><h2>Use your own files</h2>
    <p>Edit or paste any of the seven files, or choose CSV files. Common CRM column names are recognised. Ids have to match between the files, so change those that belong together before you press the button.</p>
    <label>File <select value={kind} onChange={(e) => setKind(e.target.value)}>{Object.keys(ABOUT).map((k) => <option key={k} value={k}>{k} ({edited.includes(k) ? "edited" : `${counts[k]} rows`})</option>)}</select></label>{" "}
    <label>Morning of <input type="date" value={today} onChange={(e) => setToday(e.target.value)} /></label>
    <p className="about">{ABOUT[kind]}</p>
    <textarea aria-label={`${kind} as CSV`} value={text} spellCheck={false} onChange={(e) => setDraft({ ...draft, [kind]: e.target.value })} />
    <div className="acts"><button className="main" disabled={busy || !today} onClick={() => { setFault(""); run({ ...work.files, ...draft }, edited); }}>Check these files</button>
      <label className="file">Choose CSV files <input type="file" multiple accept=".csv,.tsv,.txt" onChange={(e) => { several(e.target.files); e.target.value = ""; }} /></label></div>
    {(fault || error) && <p className="error" role="alert">{fault || `${error} The files used before are still in place.`}</p>}
  </section>;
}
