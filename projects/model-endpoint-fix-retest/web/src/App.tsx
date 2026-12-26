import { useCallback, useEffect, useRef, useState } from "react";
import { retest } from "./api";
import { Leak, Theft } from "./Findings";
import { FixForm } from "./FixForm";
import { NoteBox } from "./NoteBox";
import { OwnTable } from "./OwnTable";
import type { Ask, Result } from "./types";
import { FRESH, count, headline, percent } from "./view";

const KEY = "endpoint-retest";

function stored(): Ask {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return s?.fix && s?.bar && Array.isArray(s.customers) ? { ...FRESH, ...s } : FRESH;
  } catch {
    return FRESH;
  }
}

export default function App() {
  const [ask, setAsk] = useState<Ask>(stored);
  const [round, setRound] = useState(0); // forms start over on a reset
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const turn = useRef(0);

  const run = useCallback(async (a: Ask) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const got = await retest(a);
      if (mine === turn.current) { setResult(got); setError(""); }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  }, []);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify(ask)); } catch { /* private mode or a large table: the page works without it */ }
    const wait = setTimeout(() => void run(ask), 200);
    return () => clearTimeout(wait);
  }, [ask, run]);

  const change = (part: Partial<Ask>) => setAsk((a) => ({ ...a, ...part }));
  const p = result?.price;
  return (
    <main>
      <header>
        <div>
          <h1>Model endpoint fix retest</h1>
          <p>For security testers of machine learning systems. The client says the findings on its prediction endpoint are fixed. Your first script may now fail, but that proves little.
            Here the attacker adapts to the fix, against a model trained here, and you see what may be closed.</p>
          <p><b>Start:</b> choose what the client changed, for example <b>Only yes or no</b>, and watch both findings below.</p>
        </div>
        <button className="plain" onClick={() => { setAsk({ ...FRESH }); setRound(round + 1); }}>Reset sample data</button>
      </header>

      <section>
        <h2>Which endpoint is on the bench?</h2>
        <div className="row">
          <button className="pick" aria-pressed={ask.system === "loans"} onClick={() => change({ system: "loans" })}>Loan scoring <small>logistic model, 8 fields</small></button>
          <button className="pick" aria-pressed={ask.system === "stays"} onClick={() => change({ system: "stays" })}>Hospital readmission <small>random forest, 10 fields</small></button>
          {ask.table && <button className="pick" aria-pressed={ask.system === "own"} onClick={() => change({ system: "own" })}>Your own table <small>{ask.kind === "line" ? "logistic model" : "random forest"}</small></button>}
        </div>
      </section>

      <FixForm key={round} ask={ask} change={change} />

      {error && <p className="error" role="alert">{error} {result && "The results below belong to the setting before. "}<button className="link" onClick={() => void run(ask)}>Try again</button></p>}
      {!result && !error && <p className="wait">Training the model and attacking it. The first visit can take some seconds.</p>}
      {result && p && (
        <div aria-busy={busy} className={busy || error ? "busy" : ""}>
          <div className="verdict" aria-live="polite">
            <h2>{headline(result.theft.verdict, result.leak.verdict)}</h2>
            <p>{busy ? "Testing the new setting…" : `Measured on a model trained on ${count(Math.floor(result.rows / 2))} rows, judged on ${count(Math.ceil(result.rows / 2))} it never saw.`}</p>
          </div>
          <div className="two">
            <Theft r={result} />
            <Leak r={result} />
          </div>
          <section>
            <h2>What the fix costs honest users</h2>
            <div className="scroll"><table>
              <thead><tr><th></th><th>Before the fix</th><th>With the fix</th></tr></thead>
              <tbody>
                <tr><th>Right answers on people the model never saw</th><td>{percent(p.right_before)}</td><td>{percent(p.right)}</td></tr>
                <tr><th>Ranking: a "yes" case is placed above a "no" case</th><td>{percent(p.ranks_before)}</td><td>{percent(p.ranks)}</td></tr>
                <tr><th>Honest customers over the daily limit</th><td>not limited</td><td>{p.blocked.length} of {p.customers}{p.blocked.length > 0 && ` (${p.blocked.map(count).join(", ")} calls a day)`}</td></tr>
              </tbody>
            </table></div>
          </section>
          <NoteBox ask={ask} />
        </div>
      )}
      <OwnTable key={`own${round}`} ask={ask} change={change} />
      <footer>Both sample systems and their data are invented. The attacks run only against the model trained here, never against an address. A pasted table is used for the test and not kept on the server.</footer>
    </main>
  );
}
