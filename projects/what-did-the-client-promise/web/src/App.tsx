import { useEffect, useRef, useState } from "react";
import {
  KIND_NAMES, countLine, dayName, leftOutLine, restsOn,
  type Answer, type Promised, type Proof, type Result, type State,
} from "./lib";

interface Turn { turn_no: number; speaker: string; text: string; minute: string; marked: boolean }
interface Excerpt { date: string; turns: Turn[] }

const FAILED = "Could not work it out. Your last result is still here. Press the button again.";
const TOUR = [
  { text: "Step 1 of 4. Prepare the call. The list is read from the two calls and checked.", go: "Prepare it" },
  { text: "Step 2 of 4. Open what was left out. The coach said it, and Dana only nodded.", go: "Open it" },
  { text: "Step 3 of 4. Change Dana's answer to a clear yes. The list is worked out again.", go: "Change it" },
  { text: "Step 4 of 4. Load the next batch. The open house line stops waiting.", go: "Load it and finish" },
];

async function ask<T>(url: string, body?: unknown): Promise<T> {
  const init = body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined;
  const response = await fetch(url, init);
  if (!response.ok) throw new Error(FAILED);
  return (await response.json()) as T;
}

function Sentence({ proof, answer }: { proof: Proof; answer: Answer }) {
  const [excerpt, setExcerpt] = useState<Excerpt | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setExcerpt(null); }, [answer]);

  async function toggle() {
    setError("");
    if (excerpt) return setExcerpt(null);
    try {
      setExcerpt(await ask<Excerpt>(`/api/transcript/${proof.call_id}?turn=${proof.turn_no}&answer=${answer}`));
    } catch {
      setError("Could not open the call. Press the sentence again.");
    }
  }

  return (
    <div className="sentence">
      <button className="quote" aria-expanded={excerpt !== null} onClick={toggle}>
        <q>{proof.exact}</q>
        <small>{proof.speaker}, {proof.said_on}, minute {proof.minute}</small>
      </button>
      {error && <p role="alert" className="error">{error}</p>}
      {excerpt && (
        <ol className="excerpt" aria-label={`The call on ${excerpt.date}`}>
          {excerpt.turns.map((t) => (
            <li key={t.turn_no} className={t.marked ? "marked" : ""}>
              <b>{t.speaker}</b> <small>{t.minute}</small>
              <span>{t.text}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function Line({ p, answer, load, busy, loaded }: {
  p: Promised; answer: Answer; load: () => void; busy: boolean; loaded: boolean;
}) {
  const [open, setOpen] = useState(false);
  const proofs = restsOn(p);
  const shown = p.state === "dropped" || proofs.some((x) => x.role === "coach") ? proofs : proofs.slice(-1);
  const hasMore = p.note !== "" || p.history.length > 1 || (p.state === "kept" && loaded);
  return (
    <li className={`promise ${p.state}`}>
      <div className="head">
        <span className="word">{p.word}</span>
        <strong>{p.what}</strong>
        {p.due_words && <span className="due">“{p.due_words}” = {dayName(p.due)}</span>}
      </div>
      {shown.map((proof) => <Sentence key={`${proof.call_id}-${proof.turn_no}`} proof={proof} answer={answer} />)}
      {hasMore && (
        <>
          <button className="more" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Less" : p.state === "syncing" ? "Why not missing?" : p.moved ? "Moved: see before and now" : "More"}
          </button>
          {open && (
            <div className="detail">
              {p.note && <p>{p.note}</p>}
              {p.history.length > 1 && (
                <>
                  <p>{p.history.map((h, i) => `${i === 0 ? "First" : "Then"}: ${h.change === "dropped" ? "dropped" : dayName(h.due)}`).join(". ")}.</p>
                  {proofs.slice(0, -shown.length).map((proof) => (
                    <Sentence key={`${proof.call_id}-${proof.turn_no}`} proof={proof} answer={answer} />
                  ))}
                </>
              )}
              {p.state === "syncing" && (
                <button className="secondary" onClick={load} disabled={busy}>Load the next batch</button>
              )}
            </div>
          )}
        </>
      )}
    </li>
  );
}

export function App() {
  const [info, setInfo] = useState<State | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [answer, setAnswer] = useState<Answer>("heard");
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [leftOpen, setLeftOpen] = useState(false);
  const [tour, setTour] = useState<number | null>(null);
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  useEffect(() => { ask<State>("/api/state").then(setInfo).catch(() => setError(FAILED)); }, []);

  async function prepare(nextAnswer: Answer, nextLoaded: boolean): Promise<boolean> {
    const mine = ++latest.current;
    setBusy(true);
    setError("");
    try {
      const body = await ask<Result>("/api/prepare", { answer: nextAnswer, next_batch: nextLoaded });
      if (mine !== latest.current) return false;
      setResult(body);
      setAnswer(nextAnswer);
      setLoaded(nextLoaded);
      return true;
    } catch {
      if (mine === latest.current) setError(FAILED);
      return false;
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }

  function reset() {
    latest.current++;
    setResult(null);
    setAnswer("heard");
    setLoaded(false);
    setBusy(false);
    setError("");
    setLeftOpen(false);
    setTour(null);
    setRound((n) => n + 1);
    window.scrollTo(0, 0);
  }

  function show(selector: string) {
    requestAnimationFrame(() => document.querySelector(selector)?.scrollIntoView({ block: "center" }));
  }

  async function tourStep() {
    if (tour === 0 && (await prepare("heard", false))) setTour(1);
    if (tour === 1) {
      setLeftOpen(true);
      setTour(2);
      requestAnimationFrame(() => document.getElementById("left")?.scrollIntoView({ block: "center" }));
    }
    if (tour === 2 && (await prepare("ad", loaded))) {
      setTour(3);
      show(`.promise:nth-child(3)`);
    }
    if (tour === 3 && (await prepare(answer, true))) {
      setTour(null);
      show(".promise.kept");
    }
  }

  const counts = info?.counts;
  return (
    <main className={`${result ? "done" : ""} ${tour === null ? "" : "touring"}`}>
      <header>
        <h1>What did this client really promise on the last two calls?</h1>
        <p className="lead">
          Two recorded coaching calls go in. Out comes what the client promised, each with her own words, and where to
          pick up today.
        </p>
        <p className="context">
          Monday, January 4, 2027, 9:40 AM. You coach Dana Whitlow, a real estate agent. Calls: Friday, December 11 and
          Friday, December 18.
        </p>
        <div className="actions">
          <button className="primary" onClick={() => prepare(answer, loaded)} disabled={busy}>
            {busy ? "Reading the calls…" : "Prepare my next call"}
          </button>
          <button className="link" onClick={() => setTour(result ? 1 : 0)}>Show me in 4 steps</button>
          <button className="link" onClick={reset}>Reset sample data</button>
        </div>
        {error && <p role="alert" className="error">{error}</p>}
      </header>

      {tour !== null && (
        <aside className="tour" aria-live="polite">
          <p>{TOUR[tour].text}</p>
          <button className="primary" onClick={tourStep} disabled={busy}>{TOUR[tour].go}</button>
          <button className="link" onClick={() => setTour(null)}>Close the tour</button>
        </aside>
      )}

      {result && (
        <section aria-label="Your next call" key={`result-${round}`}>
          <p className="opening">{result.opening}</p>
          {info && (
            <label className="change">
              <span>{info.question}</span>
              <select value={answer} disabled={busy} onChange={(e) => prepare(e.target.value as Answer, loaded)}>
                {(Object.keys(info.answers) as Answer[]).map((k) => <option key={k} value={k}>{info.answers[k]}</option>)}
              </select>
            </label>
          )}
          <p className="from">Promises, read from recorded answers of a Claude model and checked now.</p>
          <ul className="promises">
            {result.promises.map((p) => (
              <Line key={`${p.kind}-${p.history[0].proofs.at(-1)?.turn_no}-${p.history[0].proofs[0].call_id}`} p={p}
                answer={answer} busy={busy} loaded={loaded} load={() => prepare(answer, true)} />
            ))}
          </ul>
          {result.more > 0 && <p>{result.more} more not shown.</p>}
          {result.ask_her.length > 0 && (
            <div className="askher">
              <h2>Ask her</h2>
              <ul>
                {result.ask_her.map((a) => (
                  <li key={a.what}>
                    {a.what}: the words leave it open.
                    {a.proofs.map((x) => <Sentence key={`${x.call_id}-${x.turn_no}`} proof={x} answer={answer} />)}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div id="left">
            <button className="leftline" aria-expanded={leftOpen} disabled={result.left_out.length === 0}
              onClick={() => setLeftOpen(!leftOpen)}>
              {leftOutLine(result.left_out.length)}
            </button>
            {leftOpen && (
              <ul className="left">
                {result.left_out.map((l) => (
                  <li key={l.what + l.quote}>
                    <strong>{l.what}</strong>
                    <p>{l.reason}</p>
                    {l.quote_stands
                      ? l.proofs.slice(0, 1).map((x) => <Sentence key={`${x.call_id}-${x.turn_no}`} proof={x} answer={answer} />)
                      : <p><q>{l.quote}</q> These words are not in the call.</p>}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <p className="copy">
            Our copy of her client database (CRM) ends {result.covered_until}.{loaded ? " The next batch is loaded." : ""}
          </p>
        </section>
      )}

      <footer key={`footer-${round}`}>
        <p>
          The clients, the coach, the calls, the client database (CRM) rows and all figures are made up. No CRM is
          connected.
        </p>
        {counts && result && (
          <details>
            <summary>{countLine(counts)}</summary>
            <ul>
              {Object.entries(counts.kinds).map(([k, v]) => (
                <li key={k}>
                  {KIND_NAMES[k] ?? k}: {v.of > 0 ? `${v.shown} of ${v.of} shown` : `${v.shown} shown`}
                </li>
              ))}
              <li>Real promises put to the coach as a question instead: {counts.asked_instead.length}</li>
              <li>Moved or dropped promises that stood under the wrong word: {counts.wrong_change.length}</li>
            </ul>
            <p>
              The limit: we wrote the calls and the answers ourselves, so this shows that the checks hold on these, not
              how they do on real calls. The 12 pairs were run once after the rules were finished.
            </p>
          </details>
        )}
        {result && (
          <details>
            <summary>Only Dana's records were read</summary>
            <p>
              {result.read.turns} turns of her calls and {result.read.rows} rows of her client database. PostgreSQL row
              level security hides every other client from the app, in one transaction that keeps nothing.
            </p>
            <pre>{result.read.sql.join("\n\n")}</pre>
          </details>
        )}
      </footer>
    </main>
  );
}
