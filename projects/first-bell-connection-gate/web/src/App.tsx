import { useCallback, useEffect, useRef, useState } from "react";
import { check, getSample, Refused } from "./api";
import { Morning } from "./Chart";
import { Editor } from "./Editor";
import { Rescue } from "./Rescue";
import type { Files, Fix, Level, Report } from "./types";
import { diff, num } from "./view";

const KEY = "bellgate-files";
const WORD: Record<Level, string> = { hold: "✕ Hold", condition: "! Ship with a condition", ship: "✓ Ship", unknown: "? No answer" };
const TRAFFIC = [70, 80, 90, 100, 110, 120, 130, 140, 150, 175, 200];

interface Work { files: Files; base: Files | null; traffic: number; back: { files: Files; base: Files | null }[] }

function stored(): Work | null {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return w && typeof w.files === "object" && Number.isInteger(w.traffic) && Array.isArray(w.back) ? w : null;
  } catch { return null; }
}

export function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const wanted = useRef<Work | null>(null);
  const turn = useRef(0);
  const top = useRef<HTMLElement>(null);

  const run = useCallback(async (next: Work) => {
    const mine = ++turn.current;
    setBusy(true);
    setError(null);
    wanted.current = next;
    try {
      const r = await check(next.files, next.base, next.traffic);
      if (mine !== turn.current) return;
      // Files and answer change together: an old answer must not stand beside files it does not speak of.
      setWork(next);
      setReport(r);
      try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private mode: a reload starts over */ }
    } catch (e) {
      if (mine === turn.current) setError(e as Error);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    const mine = ++turn.current;
    setBusy(true);
    setError(null);
    wanted.current = null;
    try {
      const s = await getSample();
      if (mine === turn.current) await run({ ...s, traffic: 100, back: [] });
    } catch (e) {
      if (mine === turn.current) { setError(e as Error); setBusy(false); }
    }
  }, [run]);

  useEffect(() => {
    const w = stored();
    if (w) void run(w); else void reset();
  }, [reset, run]);

  const replace = (files: Files, base = work!.base) =>
    run({ ...work!, files, base, back: [...work!.back, { files: work!.files, base: work!.base }].slice(-10) });
  const undo = () => run({ ...work!, ...work!.back.at(-1)!, back: work!.back.slice(0, -1) });
  const apply = (f: Fix) => {
    void replace(f.files!);
    top.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <>
      <header>
        <div><b>First bell connection gate</b><span>For the engineer who reviews the change and carries the pager. All data is invented.</span></div>
        <button onClick={reset} disabled={busy && !error}>Reset sample data</button>
      </header>
      <main ref={top}>
        <h1>Will this change run the shared database out of connections when school starts?</h1>
        <p className="lead">Autoscaler, pool size and <code>max_connections</code> sit in three files. Each looks right alone.
          This check adds them up, replays a school morning in 15-second steps, and says whether the change may ship.</p>
        {error && <p className="error stays" role="alert">{error.message.replace(/\.?$/, ".")}{report && " The answer on this page is still the one from before."}{" "}
          {!(error instanceof Refused) && <button onClick={() => (wanted.current ? run(wanted.current) : reset())}>Try again</button>}</p>}
        {work && report ? (
          <Answer work={work} report={report} busy={busy} traffic={busy && wanted.current ? wanted.current.traffic : work.traffic} undo={undo} apply={apply} replace={replace}
            setTraffic={(traffic) => run({ ...work, traffic })} />
        ) : !error && <p className="quiet">Replaying the morning…</p>}
      </main>
    </>
  );
}

interface AnswerProps {
  work: Work; report: Report; busy: boolean; traffic: number; undo: () => void; apply: (f: Fix) => void;
  replace: (files: Files, base?: Files | null) => void; setTraffic: (t: number) => void;
}

function Answer({ work, report, busy, traffic, undo, apply, replace, setTraffic }: AnswerProps) {
  const { verdict, replay, budget, before } = report;
  const levels = [...new Set([...TRAFFIC, traffic])].sort((a, b) => a - b);
  return (
    <div className={busy ? "busy" : ""} aria-busy={busy}>
      <section className="top">
        <div className="card">
          <Change base={work.base} files={work.files} />
          <div className={`verdict ${verdict.level}`} aria-live="polite">
            <span className="badge">{busy ? "Replaying the morning…" : WORD[verdict.level]}</span>
            <h2>{verdict.headline}</h2>
            {verdict.level === "hold" && report.fixes.length > 0 && <a className="button primary" href="#fixes">Compare the four fixes</a>}
            <ul>{verdict.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            {(verdict.level === "ship" || verdict.level === "condition") && <p>{edge(report)}</p>}
          </div>
          {before && before.reasons.length > 0 && verdict.level !== "unknown" && (
            <details className="before"><summary>Why the change was made: the same morning before it</summary>
              <ul>{before.reasons.map((r) => <li key={r}>{r}</li>)}</ul></details>
          )}
          <div className="row">
            <label>Traffic <select value={traffic} disabled={busy} onChange={(e) => setTraffic(Number(e.target.value))}>
              {levels.map((t) => <option key={t} value={t}>{t}% of last Monday</option>)}
            </select></label>
            {work.back.length > 0 && <button onClick={undo} disabled={busy}>Undo last change</button>}
          </div>
        </div>
        {replay && <div className="card"><Morning replay={replay} /></div>}
      </section>

      {report.fixes.length > 0 && (
        <section id="fixes">
          <h2>Before school: which fix may ship?</h2>
          <p className="lead">Each fix is written into the files and the same morning is replayed.</p>
          <div className="fixes">{report.fixes.map((f) => <FixCard key={f.id} fix={f} busy={busy} apply={apply} />)}</div>
        </section>
      )}

      {replay && <Rescue key={JSON.stringify([work.files, work.traffic])} work={work} report={report} replay={replay} />}

      {budget && budget.rows.length > 0 && (
        <section>
          <h2>The sum behind it</h2>
          <p className="lead">Every service at its maximum, all at once. {num(budget.limit)} connections allowed, minus {budget.reserved} that
            PostgreSQL reserves, minus {num(budget.other)} other sessions, leaves {num(budget.usable)}.</p>
          <div className="scroll card"><table>
            <thead><tr><th>Service</th><th>How it scales</th><th className="n">Pods at most</th><th className="n">Connections each</th>
              <th className="n">Together</th><th className="n">Extra during a deploy</th></tr></thead>
            <tbody>{budget.rows.map((r) => (
              <tr key={r.name}><td>{r.name}</td><td>{r.how}</td><td className="n">{num(r.pods)}</td><td className="n">{num(r.per_pod)}</td>
                <td className="n">{r.via ? `0, through ${r.via}` : num(r.connections)}</td><td className="n">{num(r.rollout)}</td></tr>
            ))}</tbody>
            <tfoot><tr><td colSpan={4}>{budget.free < 0 ? `${num(-budget.free)} more than there are` : `${num(budget.free)} left over`}</td>
              <td className="n">{num(budget.ceiling)} of {num(budget.usable)}</td><td /></tr></tfoot>
          </table></div>
        </section>
      )}

      <Editor work={work} busy={busy} replace={replace} />

      <section>
        <h2>What the replay takes as given</h2>
        <ul>
          {report.notes.map((n) => <li key={n}><b>{n}</b></li>)}
          <li>A pod opens its whole pool when it starts and keeps it. First come, first served.</li>
          <li>A refused pod asks again every 15 seconds. A real pod in CrashLoopBackOff waits up to 5 minutes.</li>
          <li>Time per request stays the same under load. A busy database gets slower, so the real edge comes earlier.</li>
          <li>The cluster has nodes for every pod, and a stopped pod gives its connections back at once.</li>
        </ul>
      </section>

      <Comment text={report.comment} />
    </div>
  );
}

function edge(r: { breaks_at: number | null; tried_to: number | null }) {
  if (r.breaks_at) return `Tried with more traffic in steps of 5%: it first fails at ${r.breaks_at}%.`;
  return r.tried_to ? `Tried with more traffic in steps of 5%: it holds up to ${r.tried_to}%.` : "";
}

function Change({ base, files }: { base: Files | null; files: Files }) {
  if (!base) return <p className="quiet">No earlier version of these files to compare with.</p>;
  const lines = diff(base, files);
  if (!lines.length) return <p className="quiet">The files are the same as on the main branch.</p>;
  const shown = lines.slice(0, 8);
  return (
    <div className="diff"><b>The change under review</b>
      {shown.map((l, i) => (
        <div key={i}>
          {(i === 0 || shown[i - 1].file !== l.file) && <span>{l.file}</span>}
          <code className={l.kind === "+" ? "add" : "del"}>{l.kind} {l.text.trim()}</code>
        </div>
      ))}
      {lines.length > shown.length && <span>and {lines.length - shown.length} more lines</span>}
    </div>
  );
}

function FixCard({ fix, busy, apply }: { fix: Fix; busy: boolean; apply: (f: Fix) => void }) {
  return (
    <article className={`card fix ${fix.level ?? "none"}`}>
      <h3>{fix.title}</h3>
      {fix.why_not ? <p className="quiet">{fix.why_not}</p> : <>
        <p className="what">{fix.change}</p>
        <span className="badge">{WORD[fix.level ?? "unknown"]}</span>
        <ul>{fix.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        {fix.level !== "hold" && <p>{edge(fix)}</p>}
        {fix.notes.map((n) => <p key={n} className="quiet">{n}</p>)}
        <button className={fix.level === "ship" ? "primary" : ""} disabled={busy} onClick={() => apply(fix)}
          aria-label={`Apply to the files: ${fix.title}`}>Apply to the files</button>
      </>}
    </article>
  );
}

function Comment({ text }: { text: string }) {
  const [done, setDone] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => setDone(""), [text]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setDone("Copied."); }
    catch { box.current?.select(); setDone("The browser does not allow copying. The text is selected: press Ctrl+C."); }
  };
  return (
    <section>
      <h2>Comment for the pull request</h2>
      <textarea ref={box} readOnly value={text} rows={12} aria-label="Review comment" />
      <div className="row"><button onClick={copy}>Copy the comment</button><span aria-live="polite">{done}</span></div>
    </section>
  );
}
