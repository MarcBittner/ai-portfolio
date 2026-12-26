import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Cover } from "./Cover";
import { Worth } from "./Worth";
import type { Answer, Booked, State } from "./types";

const KEY = "offer-desk-1";
/** A quick reply would put the next button under the second half of a double click. */
const SETTLE_MS = 450;
interface Kept { state: State; booked: Booked | null }

function kept(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null") as Kept | null;
    return k?.state ? k : null;
  } catch {
    return null;
  }
}

function keep(k: Kept) {
  try { localStorage.setItem(KEY, JSON.stringify(k)); } catch { /* A private window may refuse. The page still works. */ }
}

export function App() {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [sample, setSample] = useState<State | null>(null);
  const [booked, setBooked] = useState<Booked | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState(location.hash === "#parts" ? "parts" : "load");
  const working = useRef(false);

  useEffect(() => {
    const f = () => setTab(location.hash === "#parts" ? "parts" : "load");
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);

  const run = useCallback(async (what: string, job: () => Promise<Answer>, then: Booked | null = null) => {
    if (working.current) return false;
    working.current = true;
    setBusy(what);
    setError(null);
    try {
      const [a] = await Promise.all([job(), new Promise((r) => setTimeout(r, SETTLE_MS))]);
      setAnswer(a);
      setBooked(then);
      keep({ state: a.state, booked: then });
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      working.current = false;
      setBusy(null);
    }
  }, []);

  const start = useCallback((useKept: boolean) => run("Loading the desk", async () => {
    const fresh = await call<Answer>("/api/sample");
    setSample(fresh.state);
    const mine = useKept ? kept() : null;
    if (!mine) return fresh;
    try {
      return await call<Answer>("/api/desk", mine.state);
    } catch (e) {
      if (e instanceof Refused) return fresh;
      throw e;
    }
  }, useKept ? kept()?.booked ?? null : null), [run]);

  useEffect(() => { void start(true); }, [start]);

  const book = (b: Booked) => {
    if (!answer) return;
    setBooked(b);
    keep({ state: answer.state, booked: b });
  };

  return (
    <>
      <header>
        <div className="bar">
          <strong>Carrier offer desk</strong>
          <nav>
            <a href="#load" aria-current={tab === "load" ? "page" : undefined}>Cover this load</a>
            <a href="#parts" aria-current={tab === "parts" ? "page" : undefined}>What each part is worth</a>
          </nav>
          <button className="quiet" disabled={!!busy} onClick={() => { location.hash = "load"; void start(false); }}>Reset sample data</button>
        </div>
      </header>
      <main>
        {error && <p className="error" role="alert">{error}{!answer && <button onClick={() => void start(true)}>Try again</button>}</p>}
        {!answer && !error && <p className="wait">Loading the desk…</p>}
        {answer && sample && (tab === "load"
          ? <Cover answer={answer} sample={sample} booked={booked} busy={busy} run={run} book={book} />
          : <Worth state={answer.state} />)}
      </main>
      <footer>The load, the carriers and the offer log are invented. Your changes are saved in this browser and sent to the server only to be worked out.</footer>
    </>
  );
}
