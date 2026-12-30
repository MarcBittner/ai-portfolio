import { useEffect, useRef, useState } from "react";
import { DUTIES, InputError, review, teamNote, verdict, type Finding, type Inputs } from "./review";
import { REPAIRED, SAMPLE } from "./sample";

const FIELDS: [keyof Inputs, string, string][] = [
  ["sql", "Database SQL", "The Supabase migration files"],
  ["env", "Environment variables", "One NAME=value a line; names alone are enough"],
  ["vercel", "vercel.json", "The hosting configuration"],
];

const TOUR: [string, string][] = [
  ["inputs", "This is a made-up prototype someone wants to launch: its database, variable names and hosting file. Change any of it, or paste your own."],
  ["result", "The decision comes first, then each problem in plain words, with the repair to copy."],
  ["duties", "Text cannot show everything. A person ticks these off, and the decision waits for them."],
  ["note", "A short note for the team, written from the findings."],
];

function run(inputs: Inputs): { findings: Finding[] } | { error: InputError } {
  try {
    return { findings: review(inputs) };
  } catch (error) {
    if (error instanceof InputError) return { error };
    throw error;
  }
}

export default function App() {
  const [inputs, setInputs] = useState(SAMPLE);
  const [checked, setChecked] = useState<{ inputs: Inputs; result: ReturnType<typeof run> }>();
  const [done, setDone] = useState<ReadonlySet<string>>(new Set());
  const [step, setStep] = useState<number>();
  const [copied, setCopied] = useState(false);
  const result = useRef<HTMLElement>(null);
  const tour = step === undefined ? undefined : TOUR[step];

  const check = (next: Inputs) => {
    setInputs(next);
    setChecked({ inputs: next, result: run(next) });
    setCopied(false);
  };
  const show = (next: number) => {
    if (next > 0 && !checked) check(inputs);
    setStep(next);
  };

  useEffect(() => {
    if (tour) document.getElementById(tour[0])?.scrollIntoView({ block: "start" });
  }, [tour]);

  const findings = checked && "findings" in checked.result ? checked.result.findings : undefined;
  const error = checked && "error" in checked.result ? checked.result.error : undefined;
  const stale = checked && checked.inputs !== inputs;
  const decision = findings && verdict(findings, done);
  const count = (s: Finding["severity"]) => findings!.filter((f) => f.severity === s).length;
  const mark = (id: string) => (tour?.[0] === id ? "lit" : "");

  return (
    <main className={tour ? "touring" : ""}>
      <header>
        <h1>Is this prototype safe to launch?</h1>
        <p>
          A pre-launch check for a web product on Supabase and Vercel. It reads the text you paste, in your browser, and
          sends it nowhere. The sample product and its data are made up.
        </p>
        <button className="quiet" onClick={() => show(0)}>Take the guided tour</button>
      </header>

      <section id="inputs" className={mark("inputs")}>
        {FIELDS.map(([key, label, hint]) => (
          <label key={key}>
            <strong>{label}</strong> <small>{hint}</small>
            <textarea
              value={inputs[key]}
              rows={key === "sql" ? 10 : 5}
              spellCheck={false}
              aria-invalid={error?.field === key}
              onChange={(e) => setInputs({ ...inputs, [key]: e.target.value })}
            />
          </label>
        ))}
        <div className="row">
          <button onClick={() => { check(inputs); setTimeout(() => result.current?.scrollIntoView(), 0); }}>Check this product</button>
          <button className="quiet" onClick={() => check(REPAIRED)}>Load the repaired version</button>
          <button className="quiet" onClick={() => { setInputs(SAMPLE); setChecked(undefined); setDone(new Set()); }}>Reset</button>
        </div>
      </section>

      <section id="result" ref={result} className={mark("result")} aria-live="polite">
        {!checked && <p>Press “Check this product” to see the decision.</p>}
        {error && <p className="error" role="alert">{error.message}</p>}
        {stale && <p className="error">The text changed since this check. Check again.</p>}
        {findings && decision && (
          <>
            <h2 className={`verdict ${decision === "Ready to ship" ? "good" : decision === "Not ready" ? "wait" : "bad"}`}>
              {decision}
            </h2>
            <p>
              {count("blocker")} blocking · {count("high")} high · {count("medium")} medium · {count("note")} to know
            </p>
            {findings.map((f) => (
              <article key={f.id} className={f.severity}>
                <span className="tag">{f.severity === "note" ? "to know" : f.severity} · {f.area}</span>
                <h3>{f.title}</h3>
                <p>{f.plain}</p>
                <details>
                  <summary>How to repair it <small>({f.where})</small></summary>
                  <pre>{f.fix}</pre>
                </details>
              </article>
            ))}
          </>
        )}
      </section>

      <section id="duties" className={mark("duties")}>
        <h2>What only a person can confirm</h2>
        {DUTIES.map(([id, label]) => (
          <label key={id} className="duty">
            <input
              type="checkbox"
              checked={done.has(id)}
              onChange={() => {
                const next = new Set(done);
                if (!next.delete(id)) next.add(id);
                setDone(next);
              }}
            />
            {label}
          </label>
        ))}
      </section>

      <section id="note" className={mark("note")}>
        <h2>Note for the team</h2>
        {findings ? (
          <>
            <pre>{teamNote(findings, done)}</pre>
            <button
              className="quiet"
              onClick={() => navigator.clipboard.writeText(teamNote(findings, done)).then(() => setCopied(true), () => setCopied(false))}
            >
              {copied ? "Copied" : "Copy the note"}
            </button>
          </>
        ) : (
          <p>Run the check first.</p>
        )}
      </section>

      <footer>
        It finds common mistakes by reading text. It does not connect to a database or test a running product, and a clean
        result does not prove a product is secure.
      </footer>

      {tour && (
        <aside role="dialog" aria-label="Guided tour">
          <p><strong>{step! + 1} of {TOUR.length}.</strong> {tour[1]}</p>
          <div className="row">
            {step! + 1 < TOUR.length ? <button onClick={() => show(step! + 1)}>Next</button> : null}
            <button className="quiet" onClick={() => setStep(undefined)}>{step! + 1 < TOUR.length ? "Close" : "Finish tour"}</button>
          </div>
        </aside>
      )}
    </main>
  );
}
