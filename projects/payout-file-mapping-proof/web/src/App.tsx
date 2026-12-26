import { useEffect, useRef, useState } from "react";
import { apart, decode, nextAction } from "./core";
import type { Balance, Check, Load, Opened, Reading, Receipt, Search, SourceFile } from "./core";

interface Sample { files: SourceFile[]; fields: Record<string, string>; required: string[]; words: Record<string, Record<string, string>> }
interface Work { loads: Load[]; file: SourceFile; opened: Opened; reading: Reading; search: Search | null; receipt: Receipt | null; own: boolean }
const KEY = "file-proof-1";
const DIMS: [string, string][] = [["unit", "What an amount means"], ["sign", "Money in or out"], ["fee", "Fees"], ["rows", "Which rows count"], ["repeats", "Repeated orders"], ["decimal", "Decimals"], ["date_order", "Date order"]];

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server did not answer. Your work is still here. Try again in a moment."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || d === null) throw new Error(d?.detail ?? "The server could not do that. Your work is still here. Try again.");
  return d as T;
}
function stored(): Work | null {
  try { const w = JSON.parse(localStorage.getItem(KEY) ?? "null") as Work | null; return w?.file?.text && w.opened?.header && w.reading?.columns && Array.isArray(w.loads) ? w : null; } catch { return null; }
}
function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

const count = (n: number) => `${n} ${n === 1 ? "row" : "rows"}`;

function Balances({ rows }: { rows: Balance[] }) {
  if (!rows.length) return <p>The ledger is empty.</p>;
  return <table><thead><tr><th>Merchant</th><th>Currency</th><th className="n">Rows</th><th className="n">Net payout</th></tr></thead>
    <tbody>{rows.map((b) => <tr key={b.merchant + b.currency}><th scope="row">{b.merchant}</th><td data-label="Currency">{b.currency}</td><td className="n" data-label="Rows">{b.rows}</td><td className="n" data-label="Net payout">{b.total}</td></tr>)}</tbody></table>;
}

export default function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [work, setWork] = useState<Work | null>(null);
  const [check, setCheck] = useState<Check | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [text, setText] = useState("");
  const [advice, setAdvice] = useState("");
  const [name, setName] = useState("");
  const [ownError, setOwnError] = useState("");
  const [kept, setKept] = useState(true);
  const locked = useRef(false);
  const top = useRef<HTMLDivElement>(null);

  const toTop = () => top.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  /** One change at a time: a second click while the server works does nothing. */
  async function act(label: string, job: () => Promise<void>, fail = setError) {
    if (locked.current) return;
    locked.current = true; setBusy(label); setError(""); setOwnError(""); setNote("");
    let seen = label !== "change" && fail === setError; // a changed line keeps its place, a pressed button shows its result
    try { await job(); } catch (e) { fail((e as Error).message); seen = fail === setError; } finally { locked.current = false; setBusy(""); }
    if (seen) setTimeout(() => { const y = top.current?.getBoundingClientRect(); if (y && (y.top < 0 || y.top > innerHeight - 200)) toTop(); }, 60);
  }
  const body = (w: Work) => ({ loads: w.loads, file: w.file, reading: w.reading });
  async function show(w: Work) {
    const c = await call<Check>("check", body(w));
    setWork(w); setCheck(c);
    try { localStorage.setItem(KEY, JSON.stringify(w)); setKept(true); } catch { setKept(false); /* private mode, or the files are too large to keep */ }
  }
  async function open(file: SourceFile, loads: Load[], own: boolean, askModel = false) {
    const opened = await call<Opened>("open", { file, last: loads.length ? loads[loads.length - 1].reading : null, ask_model: askModel });
    await show({ loads, file, opened, reading: opened.reading, search: null, receipt: null, own });
    if (opened.refused.length) setNote(`Refused from the model: ${opened.refused.join(" ")}`);
  }
  useEffect(() => {
    act("load", async () => {
      const s = await call<Sample>("sample");
      setSample(s);
      const w = stored();
      if (w) {
        try { await show(w); return; } catch (e) {
          if ((e as Error).message.startsWith("The server")) throw e;
          localStorage.removeItem(KEY);
        }
      }
      await open(s.files[0], [], false);
    });
  }, []);

  if (!work || !check || !sample) return <main><h1>Can this payout file go into the ledger?</h1>{error ? <p className="error">{error} <button onClick={() => location.reload()}>Try again</button></p> : <p>Reading the file…</p>}</main>;

  const { reading, opened, loads, file, search, receipt } = work;
  const words = sample.words;
  const action = nextAction(check, search, !!receipt, reading);
  const nextSample = !work.own && loads.length < sample.files.length ? sample.files[loads.length] : null;
  const total = check.totals.length;

  const change = (r: Reading) => act("change", () => show({ ...work, reading: { ...r, confirmed: false }, search: null }));
  const setColumn = (field: string, col: string) => act("change", async () => {
    const cols = Object.fromEntries(Object.entries(reading.columns).filter(([f, c]) => f !== field && c !== col));
    if (col) cols[field] = col;
    const r = await call<Reading>("words", { ...body(work), reading: { ...reading, columns: cols, confirmed: false } });
    await show({ ...work, reading: r, search: null });
  });
  const find = () => act("search", async () => {
    const s = await call<Search>("search", body(work));
    if (!s.found.length) {
      setNote(s.closest ? `Tried ${s.tried} readings. None gives all totals. The closest gives ${s.closest.closed} of ${s.closest.of}, and it is set below. Look at the gaps that are left, or ask for a corrected payout advice.`
        : `Tried ${s.tried} readings. In each of them some row cannot be read. Check the columns below.`);
      if (s.closest) await show({ ...work, reading: s.closest.reading, search: null });
      return;
    }
    await show({ ...work, reading: s.found[0].reading, search: s });
    setNote(s.found.length === 1 ? `Tried ${s.tried} readings. One gives all totals, and it is set below.` : `Tried ${s.tried} readings. ${s.found.length} give all totals but post different rows.`);
  });
  const confirm = (i: number) => act("confirm", async () => {
    await show({ ...work, reading: { ...search!.found[i].reading, confirmed: true } });
    setNote(`Reading ${"ABCD"[i]} is set, as the client confirmed.`);
  });
  const load = () => act("post", async () => {
    const r = await call<Receipt>("load", body(work));
    await show({ ...work, loads: receipt ? loads : [...loads, { ...file, reading }], receipt: r });
    setNote(receipt ? `Loaded again: ${r.posted} rows posted, ${r.already} were already there. The balances did not move.` : "");
  });
  const contract = () => act("contract", async () => save("mapping-contract.json", (await call<{ text: string }>("contract", body(work))).text));
  const reset = () => act("reset", async () => { await open(sample.files[0], [], false); setText(""); setAdvice(""); setName(""); setNote("The sample files are back and the ledger is empty."); });
  const askModel = () => act("model", async () => {
    const o = await call<Opened>("open", { file, last: null, ask_model: true });
    await show({ ...work, opened: o, reading: o.reading, search: null });
    setNote([o.note, ...o.refused.map((x) => `Refused: ${x}`)].join(" "));
  });
  const own = (next: boolean) => act("own", async () => { await open({ name: name || "pasted file", text, advice }, next ? loads : [], true); toTop(); }, setOwnError);
  const pick = async (f: File | undefined, put: (s: string) => void, named = false) => {
    if (!f) return;
    if (f.size > 800_000) { setOwnError("That file is over 800 KB. Take a smaller part of it."); return; }
    setOwnError(""); put(decode(await f.arrayBuffer())); if (named) setName(f.name.slice(0, 100));
  };

  const fieldOf = Object.fromEntries(Object.entries(reading.columns).map(([f, c]) => [c, f]));
  const title = receipt ? `Loaded: ${loads[loads.length - 1].name}` : check.state === "ready" ? `Proven: ${check.closed} of ${total} payout totals match`
    : check.state === "ask" ? "Do not load yet: more than one reading fits" : check.state === "off" ? `Do not load: ${check.closed} of ${total} payout totals match` : action === "columns" ? "Do not load: a column is missing" : action === "decide" ? "Do not load yet: a word is not explained" : "Do not load: some rows cannot be read this way";

  return (
    <main aria-busy={!!busy}>
      <header>
        <div className="bar"><b>Payout file mapping proof</b><button onClick={reset} disabled={!!busy}>Reset sample data</button></div>
        <h1>Can this payout file go into the ledger?</h1>
        <p className="lead">For the engineer who connects a client's payment system to the platform. A file can load without an error and still be wrong: cents
          read as euros, refunds counted as sales. This tool proves the mapping against what the client was paid, before a row is posted.</p>
      </header>

      <div ref={top} className={`gate ${receipt ? "ready" : check.state}`} aria-live="polite">
        <p className="small">File {receipt ? loads.length : loads.length + 1}: {file.name}, {count(check.rows)}</p>
        <h2>{title}</h2>
        {receipt ? <p><b>{count(receipt.posted)} posted, {receipt.already} already there, {receipt.left_out} left out.</b> Each transaction number can be posted once.</p>
          : check.state === "off" ? <p>The file parses, but the money it adds up to is not the money the client was paid.</p>
          : check.state === "ready" ? <p>{reading.confirmed ? "The client confirmed this reading. " : ""}The rows add up to the client's payout advice for each day and currency.</p>
          : check.state === "ask" ? <p>All totals match, but the readings post different rows. A total cannot settle this. The client can.</p>
          : <ul>{check.problems.slice(0, 2).map((p) => <li key={p}>{p}</li>)}{check.problems.length + check.more_problems > 2 && <li>and {check.problems.length + check.more_problems - 2} more.</li>}</ul>}
        {!receipt && check.changes.length > 0 && <div className="changes"><b>Changed since the last file</b><ul>{check.changes.map((x) => <li key={x}>{x}</li>)}</ul></div>}
        <div className="btns">
          {action === "search" && <button className="main" onClick={find} disabled={!!busy}>{busy === "search" ? "Trying each reading…" : "Find the reading that fits"}</button>}
          {action === "columns" && <button className="main" onClick={() => document.getElementById("columns")?.scrollIntoView({ behavior: "smooth" })}>Choose the columns</button>}
          {action === "decide" && <button className="main" onClick={() => document.getElementById("words")?.scrollIntoView({ behavior: "smooth" })}>Say what the new words mean</button>}
          {action === "load" && <button className="main" onClick={load} disabled={!!busy}>Load the file</button>}
          {action === "next" && nextSample && <button className="main" onClick={() => act("next", () => open(nextSample, loads, false))} disabled={!!busy}>Take the next file</button>}
          {action === "next" && !nextSample && <button className="main" onClick={() => document.getElementById("own")?.scrollIntoView({ behavior: "smooth" })}>Bring your own file</button>}
          {receipt && <button onClick={load} disabled={!!busy}>Load it again</button>}
          {(receipt || check.state === "ready") && <button onClick={contract} disabled={!!busy}>Download the mapping contract</button>}
        </div>
        {note && <p className="note" role="status">{note}</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </div>

      {action === "answer" && search && <section className="ask">
        <h2>Ask the client one question</h2>
        <p className="small">{work.own ? "Send the question and press the button for the answer you get." : "In this sample you answer for the client."}</p>
        <div className="scroll"><table><thead><tr><th>Transaction</th><th>Order</th><th>Day</th><th>Status</th>{search.found.map((_, i) => <th key={i} className="n">Reading {"ABCD"[i]} counts</th>)}</tr></thead>
          <tbody>{search.differ.map((d) => <tr key={d.line}><th scope="row">{d.id}</th><td data-label="Order">{d.reference}</td><td data-label="Day">{d.day}</td><td data-label="Status">{d.status}{reading.statuses[d.status] === "not" ? " (not settled)" : reading.statuses[d.status] === "settled" ? " (settled)" : ""}</td>
            {d.counts.map((x, i) => <td key={i} className="n" data-label={`Reading ${"ABCD"[i]} counts`}>{x === null ? "not counted" : `${x} ${d.currency}`}{x === null && d.why?.[i] && <span className="hint">{d.why[i]}</span>}</td>)}</tr>)}</tbody></table></div>
        <div className="answers">{apart(search.found, words).map((says, i) => <div key={i}><p><b>{"ABCD"[i]}.</b> {says}</p>
          <button className="main" onClick={() => confirm(i)} disabled={!!busy}>Client confirms {"ABCD"[i]}</button></div>)}</div>
        <details><summary>The question, ready to send</summary><pre>{search.question}</pre>
          <button onClick={async () => { try { await navigator.clipboard.writeText(search.question); setNote("The question is on your clipboard."); } catch { setNote("The browser refused the clipboard. Select the text and copy it."); } }}>Copy the question</button></details>
      </section>}

      <div className="two">
        <div>
        <section>
          <h2>The proof</h2>
          <p className="small">What the rows add up to in this reading, next to the payout advice the client sent.</p>
          {total ? <table><thead><tr><th>Payout day</th><th>Currency</th><th className="n">Rows add up to</th><th className="n">Client was paid</th><th className="n">Gap</th></tr></thead>
            <tbody>{check.totals.map((t) => { const good = t.gap !== null && Number(t.gap) === 0; return <tr key={t.day + t.currency} className={good ? "good" : "off"}><th scope="row">{t.day}</th><td data-label="Currency">{t.currency}</td><td className="n" data-label="Rows add up to">{t.file}</td>
              <td className="n" data-label="Client was paid">{t.advice ?? "no advice"}</td><td className="n gap" data-label="Gap">{t.gap === null ? "cannot prove" : good ? "✓ 0" : t.gap}{t.hints.map((h) => <span className="hint" key={h}>{h}</span>)}</td></tr>; })}</tbody></table>
            : <p>No totals until each row can be read.</p>}
          {check.problems.length > 0 && total > 0 && <p className="small">Rows that cannot be read are missing from these sums.</p>}
          {check.left_out.length > 0 && <><h3>Rows left out</h3><ul className="plain">{check.left_out.map((x) => <li key={x.line}>Line {x.line}, {x.id}: {x.amount} {x.currency}, {x.why}</li>)}</ul></>}
        </section>
        <section><h2>Ledger</h2><p className="small">{loads.length ? `From ${loads.map((x) => x.name).join(", ")}.` : "Nothing is posted until a file is proven."}</p><Balances rows={receipt?.balances ?? check.balances} /></section>
        </div>
        <section>
          <h2>The reading</h2>
          <p className="small">{opened.note} {!receipt ? "Change a line and the proof runs again." : ""}</p>
          <div className="pairs">{DIMS.map(([k, label]) => <label key={k}>{label}<select value={reading[k as "unit"]} disabled={!!busy || !!receipt} onChange={(e) => change({ ...reading, [k]: e.target.value })}>
            {Object.entries(words[k]).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>)}</div>
          <h3 id="columns">Columns</h3>
          <div className="cols">{Object.entries(sample.fields).map(([f, label]) => <label key={f}>{label}{sample.required.includes(f) ? "" : " (optional)"}<select value={reading.columns[f] ?? ""} disabled={!!busy || !!receipt} onChange={(e) => setColumn(f, e.target.value)}>
            <option value="">none</option>{opened.header.map((h) => <option key={h}>{h}</option>)}</select></label>)}</div>
          <div id="words">{(["types", "statuses"] as const).map((g) => Object.keys(reading[g]).length > 0 && <div key={g}><h3>{g === "types" ? "Words in the type column" : "Words in the status column"}</h3>
            <div className="cols">{Object.entries(reading[g]).map(([w, m]) => <label key={w} className={m === "?" ? "open" : ""}>{w || "(empty)"}<select value={m} disabled={!!busy || !!receipt} onChange={(e) => change({ ...reading, [g]: { ...reading[g], [w]: e.target.value } })}>
              {m === "?" && <option value="?">choose</option>}{g === "types" ? <><option value="in">money in</option><option value="out">money out</option></> : <><option value="settled">settled</option><option value="not">not settled</option></>}</select></label>)}</div></div>)}</div>
          <div className="phone"><p>Now: <b>{title}</b></p><button onClick={toTop}>Back to the result</button></div>
          {!receipt && <button onClick={askModel} disabled={!!busy}>{busy === "model" ? "Asking the model…" : "Ask the AI model for the columns"}</button>}
          {!receipt && <p className="small">The model gets column names and shapes such as 99.99.9999, not the values. Its answer still has to pass the proof.</p>}
        </section>
      </div>

      <section>
        <h2>First rows of the file</h2>
        {!work.own && <p className="small">The sample comes from a German system. Under each column name you see what it is read as.</p>}
        <div className="scroll" tabIndex={0} role="region" aria-label="First rows of the file"><table className="raw"><thead><tr>{opened.header.map((h) => <th key={h}>{h}<span className="small">{fieldOf[h] ? sample.fields[fieldOf[h]] : "not used"}</span></th>)}</tr></thead>
          <tbody>{opened.sample.map((r, i) => <tr key={i}>{r.map((x, j) => <td key={j}>{x}</td>)}</tr>)}</tbody></table></div>
      </section>

      <section id="own">
          <h2>Bring your own file</h2>
          <p className="small">CSV with a header line, at most 3,000 rows. The payout advice has the columns date, currency and total. The server works on both and keeps neither. Your browser does.</p>
          <div className="two"><div>
          <label>Transaction file<input type="file" accept=".csv,.txt,.tsv,text/csv,text/plain" onChange={(e) => pick(e.target.files?.[0], setText, true)} /></label>
          <label>or paste it<textarea rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder={"txn_id,date,type,amount,currency\n1,2026-04-01,sale,1250,EUR"} /></label>
          </div><div>
          <label>Payout advice<input type="file" accept=".csv,.txt,text/csv,text/plain" onChange={(e) => pick(e.target.files?.[0], setAdvice)} /></label>
          <label>or paste it<textarea rows={4} value={advice} onChange={(e) => setAdvice(e.target.value)} placeholder={"date,currency,total\n2026-04-01,EUR,12.50"} /></label>
          </div></div>
          <div className="btns"><button onClick={() => own(false)} disabled={!!busy || !text.trim() || !advice.trim()}>Open with an empty ledger</button>
            <button onClick={() => own(true)} disabled={!!busy || !text.trim() || !advice.trim() || !loads.length || loads.length >= 8}>Open as the next file</button></div>
          <p className="small">The next file needs a loaded file before it, and room among at most 8.{kept ? "" : " Your browser could not keep this work. A reload will lose it."}</p>
          {ownError && <p className="error" role="alert">{ownError}</p>}
      </section>
      <footer className="small">The files, merchants and amounts are invented.</footer>
    </main>
  );
}
