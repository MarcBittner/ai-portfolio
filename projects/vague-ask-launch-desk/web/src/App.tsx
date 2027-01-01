import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { LiveSection } from "./Live";
import type { Answer, Desk, Event, Question } from "./types";
import { count, filterRows, money, nextStep, type Filter } from "./view";

export default function App() {
  const [now, setNow] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<Filter>("open");
  const [notARule, setNotARule] = useState("");
  const working = useRef(false);

  const run = useCallback(async (work: () => Promise<Answer>): Promise<boolean> => {
    if (working.current) return false; // a second click while the first is on its way
    working.current = true;
    setBusy(true);
    setError("");
    try {
      setNow(await work());
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      if (e instanceof api.Refused && e.stale) setNow(await api.open().catch(() => null));
      return false;
    } finally {
      working.current = false;
      setBusy(false);
    }
  }, []);

  useEffect(() => { void run(api.open); }, [run]);

  if (!now) {
    return <main className="wait">{error ? <><p role="alert">{error}</p><button className="main" onClick={() => run(api.open)}>Try again</button></> : <p>Opening the desk…</p>}</main>;
  }
  const d = now.desk;
  const act = (event: Event) => run(() => api.step(now, event));
  const show = (f: Filter) => { setFilter(f); document.getElementById("past")?.scrollIntoView({ behavior: "smooth" }); };

  return (
    <>
      <header>
        <div><strong>Vague ask launch desk</strong><span>For the engineer who has to build what Operations asked for</span></div>
        <button disabled={busy} onClick={() => { setFilter("open"); setNotARule(""); void run(() => api.reset(now)); }}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        <Hero d={d} busy={busy} act={act} show={show} notARule={notARule === d.odd.rule?.value} skip={() => setNotARule(d.odd.rule?.value ?? "")} />
        {error && <div className="error" role="alert"><span>{error}</span><button onClick={() => setError("")}>Close</button></div>}
        <div className="two">
          <Ask d={d} busy={busy} act={act} />
          <Questions d={d} busy={busy} act={act} show={show} />
        </div>
        <LiveSection now={now} busy={busy} act={act} send={(row) => run(() => api.request(now, row))} />
        <Past d={d} busy={busy} act={act} filter={filter} setFilter={setFilter} />
        <footer>All customers, orders and requests are invented.</footer>
      </main>
    </>
  );
}

type Props = { d: Desk; busy: boolean; act: (e: Event) => Promise<boolean> };

function Hero({ d, busy, act, show, notARule, skip }: Props & { show: (f: Filter) => void; notARule: boolean; skip: () => void }) {
  const next = nextStep(d, notARule);
  const version = d.versions.length + 1;
  const rule = d.odd.rule;
  const waiting = d.live.filter((x) => !x.who).length;
  const launch = (main: boolean) => <button className={main ? "main" : ""} disabled={busy || !d.changed} onClick={() => act({ kind: "launch" })}>Launch version {version}</button>;
  const card = {
    take_past: {
      head: `Past decisions already answer ${d.from_past.count} of the ${count(d.questions.length, "question")}`,
      text: `${d.from_past.count === 1 ? "One" : "For each, one"} answer fits at least 90% of the past decisions it touches. Taking ${d.from_past.count === 1 ? "it" : "them"} leaves ${count(d.from_past.left_questions, "question")} and ${count(d.from_past.hand, "open request")}.`,
      button: <button className="main" disabled={busy} onClick={() => act({ kind: "take_past" })}>{d.from_past.count === 1 ? "Take this answer" : "Take these answers"}</button>,
    },
    add_rule: {
      head: rule && `A rule nobody wrote down: ${rule.value} requests go to ${d.outcomes[rule.outcome]}`,
      text: rule && `People decided ${rule.hits} of ${count(rule.of, `${rule.value} request`)} this way. For ${rule.explains} of them no reading of the ask gives that result.`,
      button: rule && <><button className="main" disabled={busy} onClick={() => act({ kind: "add_rule", field: rule.field, value: rule.value, outcome: rule.outcome })}>Add this rule</button><button disabled={busy} onClick={skip}>Not a rule</button></>,
    },
    launch: {
      head: d.hand ? `Good to launch with ${count(d.questions.length, "open question")}` : "Good to launch",
      text: `A rule decides what has one result under every open answer. The rest waits for a person: ${d.hand} of ${d.total} past requests.`,
      button: launch(true),
    },
    next_week: {
      head: `Version ${d.versions.length} is live`,
      text: `${count(d.next_week, "new request")} came in since. See which ones it decides and which ones it holds.`,
      button: <button className="main" disabled={busy} onClick={async () => { if (await act({ kind: "next_week" })) document.getElementById("live")?.scrollIntoView({ behavior: "smooth" }); }}>Send the new requests</button>,
    },
    answer: {
      head: `${count(waiting, "new request")} ${waiting === 1 ? "waits" : "wait"} for an answer`,
      text: "Nothing was guessed. Get the answer from Operations, pick it below, then launch the next version.",
      button: <button className="main" onClick={() => document.getElementById("questions")?.scrollIntoView({ behavior: "smooth" })}>Go to the questions</button>,
    },
    done: {
      head: `Version ${d.versions.length} is live`,
      text: `${waiting ? `${count(waiting, "request")} still ${waiting === 1 ? "waits" : "wait"} for a person. ` : ""}Send a request of your own below, or change an answer and see what it does.`,
      button: null,
    },
  }[next];

  return (
    <section className="hero">
      <div className="state">
        <h1>Operations wants credit requests decided automatically. {d.hand ? "Which answers do we need first?" : "The ask is clear."}</h1>
        <p>This page tries each reading of their text on past requests, then launches what is clear.</p>
        <p className="figure"><b>{d.hand}</b> of {d.total} past requests could go either way, depending on how you read the ask.</p>
        <div className="bar" role="img" aria-label={`${d.auto} decided by rule, ${d.hand} open`}>
          <i style={{ width: `${(100 * d.auto) / d.total}%` }} />
        </div>
        <p className="legend">
          <button className="link" onClick={() => show("rule")}>{d.auto} have one result</button>
          <button className="link" onClick={() => show("open")}>{d.hand} open, worth {money(d.hand_amount)}</button>
          {d.compared > 0 && <button className="link" onClick={() => show("differ")}>{d.agree} of {d.compared} match what people did</button>}
        </p>
      </div>
      <div className="next">
        <h2><small>Next</small>{card.head}</h2>
        <p>{card.text}</p>
        <div className="buttons">{card.button}{next !== "launch" && launch(false)}</div>
        {next !== "launch" && d.changed && <p className="quiet">You can launch at any time. Open requests are held, not guessed.</p>}
      </div>
    </section>
  );
}

function Ask({ d, busy, act }: Props) {
  const [text, setText] = useState(d.ask);
  useEffect(() => setText(d.ask), [d.ask]);
  return (
    <section>
      <h2>The ask, sentence by sentence</h2>
      <ol className="ask">
        {d.sentences.map((s) => (
          <li key={s.quote + s.rule} className={s.rule || s.outcome ? "" : "idle"}>
            <q>{s.quote}</q>
            <p>
              {s.words.map((w) => <span key={w.id} className={`word ${w.state}`}>{w.state === "open" ? `${w.word}: open` : w.label}</span>)}
              {s.note && <span>{s.note}</span>}
              {s.outcome && <span className="then">→ <Result d={d} value={s.outcome} /></span>}
              {s.added && <><span className="tag">added by you, wins over the others</span><button className="link" disabled={busy} onClick={() => act({ kind: "remove_rule", rule: s.rule })}>Remove</button></>}
            </p>
          </li>
        ))}
      </ol>
      <p className="quiet">{d.reading.by === "model" ? <>Read by a model ({d.reading.reader}). Code checked that its quotes, fields and dollar amounts fit the ask.</> : <>Read by the built-in word list, not by a model: {d.reading.why}.</>}</p>
      <details>
        <summary>Use your own ask</summary>
        <label>What Operations wrote, one rule per sentence
          <textarea rows={7} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={busy || !text.trim()} onClick={() => act({ kind: "ask", text })}>{busy ? "Reading…" : "Read this ask"}</button>
        <p className="quiet">Your answers start over. Results it knows: {Object.values(d.outcomes).join(", ")}.</p>
      </details>
    </section>
  );
}

function Questions({ d, busy, act, show }: Props & { show: (f: Filter) => void }) {
  const [copied, setCopied] = useState("");
  const [all, setAll] = useState(false);
  const shown = d.questions.filter((q, i) => all || i < TOP || q.waiting.length);
  const note = useRef<HTMLTextAreaElement>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(d.message); setCopied("Copied"); }
    catch { note.current?.select(); setCopied("Select the text and copy it"); }
    setTimeout(() => setCopied(""), 2500);
  };
  return (
    <section id="questions">
      <h2>{d.questions.length ? `${count(d.questions.length, "answer")} would change a result` : "No open question changes a result"}</h2>
      {d.questions.length > 0 && <p className="quiet">First comes the question whose likeliest answer closes the most requests.</p>}
      {shown.map((q, i) => <QuestionCard key={q.id} q={q} first={i === 0 || q.waiting.length > 0} {...{ d, busy, act, show }} />)}
      {d.questions.length > TOP && <button onClick={() => setAll(!all)}>{all ? `Show the first ${TOP}` : `Show all ${d.questions.length} questions`}</button>}
      <details>
        <summary>Message to Operations</summary>
        <textarea ref={note} readOnly rows={10} value={d.message} aria-label="Message to Operations" />
        <button onClick={copy}>{copied || "Copy the message"}</button>
      </details>
      {d.answered.length > 0 && (
        <details>
          <summary>{count(d.answered.length, "answer")} taken</summary>
          <ul className="taken">{d.answered.map((a) => (
            <li key={a.id}><span>{a.title}{a.id.startsWith("order:") && <em> {a.quotes.join(" / ")}</em>}</span>
              <b>{a.label}</b><small>{a.by === "past" ? "from past decisions" : "your answer"}</small>
              <button className="link" disabled={busy} onClick={() => act({ kind: "answer", question: a.id, option: null })}>Reopen</button></li>))}</ul>
        </details>
      )}
      {d.idle.length > 0 && (
        <details>
          <summary>{count(d.idle.length, "question")} not worth asking yet</summary>
          <p className="quiet">No request so far gets another result from these. If a new one does, it is held and the question moves up.</p>
          <ul className="taken">{d.idle.map((a) => <li key={a.id}><span>{a.title}{a.id.startsWith("order:") && <em> {a.quotes.join(" / ")}</em>}</span></li>)}</ul>
        </details>
      )}
    </section>
  );
}

function QuestionCard({ q, first, d, busy, act, show }: Props & { q: Question; first: boolean; show: (f: Filter) => void }) {
  const [value, setValue] = useState("");
  return (
    <details className="question" open={first}>
      <summary><span>{q.title}</span>{q.quotes.length > 1 && <em>{q.quotes.join(" / ")}</em>}<small>{q.past.length ? count(q.past.length, "past request") : "no past request"}{q.waiting.length > 0 && <b> · {q.waiting.length} waiting now</b>}</small></summary>
      {q.quotes.length === 1 && <q>{q.quotes[0]}</q>}
      <div className="options">
        {q.options.map((o) => (
          <button key={o.key} disabled={busy} className={o.key === q.best ? "fits" : ""} onClick={() => act({ kind: "answer", question: q.id, option: o.key })}>
            <b>{o.label}</b>
            <small>{q.of ? `fits ${o.fits} of ${q.of} past decisions` : "no past decision to compare"} · leaves {o.left} open</small>
          </button>
        ))}
      </div>
      <div className="foot">
        {q.takes_number && (
          <form onSubmit={async (e) => { e.preventDefault(); if (await act({ kind: "option", question: q.id, value })) setValue(""); }}>
            <label>Another number <input inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} size={7} /></label>
            <button disabled={busy || !value.trim()}>Add as an answer</button>
          </form>
        )}
        {q.past.length > 0 && <button className="link" onClick={() => show(`q:${q.id}`)}>Show the {count(q.past.length, "request")}</button>}
      </div>
    </details>
  );
}

const PAGE = 10;
const TOP = 5;

function Past({ d, busy, act, filter, setFilter }: Props & { filter: Filter; setFilter: (f: Filter) => void }) {
  const [all, setAll] = useState(false);
  const [csv, setCsv] = useState(d.csv);
  useEffect(() => setCsv(d.csv), [d.csv]);
  useEffect(() => setAll(false), [filter]);
  const known = filter.startsWith("q:") && !d.questions.some((q) => "q:" + q.id === filter) ? "open" : filter;
  const rows = filterRows(d, known);
  const names: [Filter, string][] = [["open", "Could go either way"], ["rule", "One result"], ["differ", "People decided what no reading gives"], ["all", "All"],
    ...d.questions.map((q): [Filter, string] => [`q:${q.id}`, q.id.startsWith("order:") ? `Which wins: ${q.quotes.join(" / ")}` : q.title])];
  return (
    <section id="past">
      <h2>Past requests, and what the ask says about each</h2>
      <label>Show <select value={known} onChange={(e) => setFilter(e.target.value as Filter)}>
        {names.map(([k, n]) => <option key={k} value={k}>{n} ({filterRows(d, k).length})</option>)}</select></label>
      {rows.length === 0 ? <p className="quiet">No request is in this group.</p> : (
        <div className="scroll"><table>
          <thead><tr><th>Request</th><th>Customer</th><th>For</th><th className="num">Amount</th><th className="num">Ordered / delivered</th><th className="num">Last request</th><th>People did</th><th>The ask says</th></tr></thead>
          <tbody>{rows.slice(0, all ? undefined : PAGE).map((r) => (
            <tr key={r.id}>
              <td>{r.id}<small>{r.requested_on}</small></td>
              <td>{r.customer}<small>{r.plan}, {count(r.customer_months, "month")}, {r.unpaid_invoices} unpaid</small></td>
              <td>{r.item}</td><td className="num">{money(r.amount)}</td>
              <td className="num" data-l="Ordered / delivered">{r.days_since_order} / {r.days_since_delivery} days ago</td>
              <td className="num" data-l="Last request">{r.days_since_last_credit === null ? "none" : `${r.days_since_last_credit} days ago`}</td>
              <td data-l="People did">{r.decided ? <Result d={d} value={r.decided} /> : "–"}</td>
              <td data-l="The ask says">{r.possible.length === Object.keys(d.outcomes).length ? <span className="either">any result</span> : r.possible.map((p, i) => <span key={p}>{i > 0 && " or "}<Result d={d} value={p} /></span>)}
                <small>{r.because.join(" / ")}</small></td>
            </tr>))}</tbody>
        </table></div>
      )}
      {rows.length > PAGE && <button onClick={() => setAll(!all)}>{all ? `Show the first ${PAGE}` : `Show all ${rows.length}`}</button>}
      <details>
        <summary>Use your own past requests</summary>
        <label>CSV with these columns. decided may stay empty. At most 400 lines.
          <textarea className="csv" rows={9} spellCheck={false} value={csv} onChange={(e) => setCsv(e.target.value)} /></label>
        <button disabled={busy || !csv.trim()} onClick={() => act({ kind: "past", csv })}>Use these requests</button>
        <p className="quiet">This clears the launched versions. Reset sample data deletes the rows from the server.</p>
      </details>
    </section>
  );
}

export function Result({ d, value }: { d: Desk; value: string }) {
  return <span className={`result ${value}`}>{d.outcomes[value]}</span>;
}
