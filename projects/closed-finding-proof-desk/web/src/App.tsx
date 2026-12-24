import { useEffect, useRef, useState } from "react";
import { evaluate, getSample, Refused, UNREACHABLE, writeNote } from "./api";
import { Field } from "./Field";
import { Findings } from "./Findings";
import { OwnData } from "./OwnData";
import type { Files, Note, Policy, Question, Result, Sample } from "./types";
import { addRows, changes, headlineAdvice, needsAction, validDate, validDays } from "./view";

const RULES: [keyof Policy, string][] = [
  ["critical", "Critical"], ["kev", "KEV"], ["high", "High"], ["medium", "Medium"], ["low", "Low"],
  ["exception_days", "Longest exception"],
];
const pct = (n: number | null) => (n === null ? "n/a" : `${n}%`);
const reasons = (e: unknown) => (e instanceof Refused ? e.problems : [String(e)]);

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [question, setQuestion] = useState<Question | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [rescan, setRescan] = useState<{ before: Result | null } | null>(null);
  const [ownFiles, setOwnFiles] = useState(false);
  const [shownOwn, setShownOwn] = useState(false);
  const [resets, setResets] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [note, setNote] = useState<Note | "writing" | null>(null);
  const latest = useRef(0);

  const fresh = (s: Sample): Question => ({ files: s.files, as_of: s.as_of, policy: s.policy, scope: "critical_kev" });

  function reset(s: Sample) {
    setQuestion(fresh(s));
    setRescan(null);
    setOwnFiles(false);
    setOpen(null);
    setShowAll(false);
    setErrors([]);
    setResets((n) => n + 1);
  }

  useEffect(() => {
    getSample().then((s) => { setSample(s); reset(s); }, (e) => setErrors(reasons(e)));
  }, []);

  useEffect(() => {
    if (!question) return;
    const mine = ++latest.current;
    setNote(null);
    const wait = setTimeout(() => {
      evaluate(question).then(
        (r) => {
          if (mine !== latest.current) return;
          setResult(r);
          setShownOwn(ownFiles);
          setErrors([]);
        },
        (e) => { if (mine === latest.current) setErrors(reasons(e)); },
      );
    }, 150);
    return () => clearTimeout(wait);
  }, [question]);

  if (!question || !result || !sample) {
    return (
      <main>
        <h1>Closed is not fixed</h1>
        {errors.length
          ? <div role="alert">{errors.join(" ")} <button onClick={() => location.reload()}>Try again</button></div>
          : <p>Loading the sample…</p>}
      </main>
    );
  }

  const set = (change: Partial<Question>) => setQuestion({ ...question, ...change });
  // A before-and-after comparison only means something under the same rules.
  const setRule = (change: Partial<Question>) => {
    if (rescan) setRescan({ before: null });
    set(change);
  };

  function addRescan() {
    if (!question || !sample || !result) return;
    setRescan({ before: result });
    set({
      files: {
        ...question.files,
        scans: addRows(question.files.scans, sample.rescan.scans),
        retests: addRows(question.files.retests, sample.rescan.retests),
      },
    });
  }

  function makeNote() {
    const mine = latest.current;
    setNote("writing");
    writeNote(question!).then(
      (n) => { if (mine === latest.current) setNote(n); },
      (e) => { if (mine === latest.current) { setNote(null); setErrors(reasons(e)); } },
    );
  }

  function jump(ticket: string) {
    const f = result!.findings.find((x) => x.tickets.includes(ticket));
    if (!f) return;
    setShowAll(!needsAction(f) || showAll);
    setOpen(f.key);
    requestAnimationFrame(() => document.getElementById(`f-${f.ticket}`)?.scrollIntoView({ block: "start" }));
  }

  const before = rescan?.before && rescan.before !== result ? rescan.before : null;
  const moved = before ? changes(before, result) : [];
  const listed = result.findings.filter((f) => showAll || needsAction(f));
  const what = result.scope === "all" ? "all severities" : "Critical and KEV (known exploited)";

  return (
    <main>
      <header>
        <div>
          <h1>Closed is not fixed</h1>
          <p className="lead">
            For whoever reports the vulnerability SLA. Each closed ticket is checked against scans, retests and
            exceptions, so you know which closures hold up before an auditor asks.
          </p>
          <p className="muted">
            On-time remediation, {what}, as of {result.as_of}. {shownOwn ? "Your exports." : "Invented data."}
          </p>
        </div>
        <button className="quiet" onClick={() => reset(sample)}>Reset sample data</button>
      </header>

      {errors.length > 0 && (
        <div role="alert">
          <strong>Not checked. The figures below are from the last input that could be read.</strong>
          <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
          {errors.includes(UNREACHABLE) && <button onClick={() => setQuestion({ ...question })}>Try again</button>}
        </div>
      )}

      <section className="hero">
        <div>
          <span>Ticket tracker says</span>
          <strong>{pct(result.reported.pct)}</strong>
          <span className="muted">{result.reported.met} of {result.reported.total} tickets on time</span>
        </div>
        <div className={(result.proven.pct ?? 0) < (result.reported.pct ?? 0) ? "truth short" : "truth"}>
          <span>Evidence shows</span>
          <strong>{pct(result.proven.pct)}</strong>
          <span className="muted">{result.proven.met} of {result.proven.total} findings proven on time</span>
        </div>
        <div className="advice">
          <p>{headlineAdvice(result)}</p>
          {!ownFiles && !rescan && (
            <p className="muted start">Start here: add this week's scans and retests, and see which closures hold.</p>
          )}
          {!ownFiles && (
            <button onClick={addRescan} disabled={!!rescan}>
              {rescan ? "This week's rescan added" : "Add this week's rescan"}
            </button>
          )}
          <button className="quiet" onClick={makeNote} disabled={note === "writing"}>
            {note === "writing" ? "Writing…" : "Write Monday note"}
          </button>
        </div>
      </section>

      {note && note !== "writing" && (
        <section className="panel note" aria-live="polite">
          <h2>Monday note</h2>
          <p className="muted">
            {note.source === "model" ? `Written by ${note.label}. ` : "Rule-based answer, no model text. "}
            {note.detail} The first line is computed.
          </p>
          <pre>{note.text}</pre>
        </section>
      )}

      {before && (
        <section className="panel changed" aria-live="polite">
          <h2>
            What the rescan changed: {pct(before.proven.pct)} to {pct(result.proven.pct)}
          </h2>
          <ul>
            {moved.map((m) => (
              <li key={m.ticket}>
                <button className="link" onClick={() => jump(m.ticket)}>{m.ticket}</button> {m.from} → <strong>{m.to}</strong>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="panel">
        <h2>Why the two numbers differ</h2>
        <ol className="steps">
          {result.steps.map((s, i) => (
            <li key={s.key} className={i && !s.tickets.length ? "idle" : ""}>
              <span className="label">
                {s.label}
                <span className="ids">
                  {s.tickets.slice(0, 8).map((t) => (
                    <button key={t} className="link" onClick={() => jump(t)}>{t}</button>
                  ))}
                  {s.tickets.length > 8 && <span className="muted">and {s.tickets.length - 8} more</span>}
                </span>
              </span>
              <span className="bar"><span style={{ width: `${s.pct ?? 0}%` }} /></span>
              <span className="figure"><strong>{pct(s.pct)}</strong> <span className="muted">{s.met}/{s.total}</span></span>
            </li>
          ))}
        </ol>
        {result.findings.some((f) => f.verdict === "no_proof") && (
          <p className="muted">No proof does not mean not fixed. It means the figure cannot be defended yet.</p>
        )}
      </section>

      <section className="panel">
        <div className="title">
          <h2>{showAll ? "Every finding" : "To act on this week"} ({listed.length})</h2>
          <button className="quiet" onClick={() => setShowAll(!showAll)}>
            {showAll ? "Show only what needs action" : `Show all ${result.findings.length}`}
          </button>
        </div>
        <Findings findings={listed} open={open} onOpen={setOpen} />
      </section>

      <div className="columns">
        <section className="panel">
          <h2>Order this proof first</h2>
          {result.plan.length === 0 && <p className="muted">No closure is waiting for proof.</p>}
          <ol className="plan">
            {result.plan.map((p) => (
              <li key={p.action}>
                <strong>{p.action}</strong>
                <span className="muted">
                  {p.team} · settles {p.settles}{p.kev > 0 && ` · ${p.kev} KEV`} · {p.tickets.join(", ")}
                </span>
              </li>
            ))}
          </ol>
          <p className="muted">
            Logged-in scans in the last {result.coverage.days} days reach {result.coverage.covered} of{" "}
            {result.coverage.live} live assets.
            {result.coverage.silent.length > 0 && ` Missing: ${result.coverage.silent.join(", ")}.`}
            {result.coverage.unlisted.length > 0 &&
              ` Scanned but not in the asset list: ${result.coverage.unlisted.join(", ")}.`}
          </p>
        </section>

        <section className="panel">
          <h2>Who to talk to</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Team</th><th>Reopen</th><th>Past due</th><th>No proof</th><th>Late</th></tr></thead>
              <tbody>
                {result.teams.filter((t) => t.reopen + t.overdue + t.unproven + t.late > 0).map((t) => (
                  <tr key={t.team}>
                    <th>{t.team}</th><td>{t.reopen}</td><td>{t.overdue}</td><td>{t.unproven}</td><td>{t.late}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="panel rules">
        <h2>Your rules</h2>
        <label>
          Count
          <select value={question.scope} onChange={(e) => setRule({ scope: e.target.value as Question["scope"] })}>
            <option value="critical_kev">Critical and KEV</option>
            <option value="all">All severities</option>
          </select>
        </label>
        <Field key={`date-${resets}`} label="Report date" type="date" value={question.as_of} valid={validDate}
          hint="Use a full date from 2000 on." onValue={(as_of) => setRule({ as_of })} />
        {RULES.map(([key, label]) => (
          <Field key={`${key}-${resets}`} label={`${label} (days)`} type="number" value={String(question.policy[key])}
            valid={validDays} hint="Use 1 to 730."
            onValue={(days) => setRule({ policy: { ...question.policy, [key]: Number(days) } })} />
        ))}
        <ul className="muted">
          <li>
            Proof of a fix, dated after the flaw was last seen: a clean logged-in scan for host flaws, any clean scan
            for network flaws, a passed retest for bounty and pen test findings.
          </li>
          <li>
            Who may sign an exception: a director. For Critical, a VP. For KEV, the CISO. High, Critical and KEV also
            need a compensating control.
          </li>
          <li>Critical and KEV exceptions may run for the longest exception set above, others for twice that.</li>
          <li>A finding that comes back keeps its first date, even after a clean scan in between.</li>
          <li>Before its due date, a finding counts only if its closure holds.</li>
        </ul>
      </section>

      <OwnData files={question.files} onCheck={(files) => {
        setOwnFiles((Object.keys(files) as (keyof Files)[]).some((k) => files[k] !== sample.files[k]));
        setRescan(null);
        setOpen(null);
        setQuestion({ ...question, files: { ...files } });
        window.scrollTo({ top: 0 });
      }} />
    </main>
  );
}
