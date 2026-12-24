import { useCallback, useEffect, useRef, useState } from "react";
import { check, type Source } from "./api";
import { Findings } from "./Findings";
import { OwnFiles } from "./OwnFiles";
import { Plan } from "./Plan";
import { Runs } from "./Runs";
import type { Files, Fix, Report } from "./types";
import { toggle, when, windowFor } from "./view";

const WINDOW = "2026-12-17T18:00:00Z";
type Tab = "production" | "staging" | "own";

const named = (): Tab => (["staging", "own"] as const).find((t) => location.hash === `#${t}`) ?? "production";

export function App() {
  const [tab, setTab] = useState<Tab>(named);
  const [files, setFiles] = useState<Files | null>(null);
  const [checked, setChecked] = useState<Files | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [window, setWindow] = useState(WINDOW);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);
  const last = useRef<() => void>(() => {});

  const ask = useCallback(async (source: Source, at: string | null, fixes: Fix[], advise = false) => {
    last.current = () => void ask(source, at, fixes, advise);
    const mine = ++latest.current;
    setBusy(true);
    setError("");
    try {
      const found = await check(source, at, fixes, advise);
      if (mine !== latest.current) return;
      setReport(found);
      setWindow(found.window);
    } catch (problem) {
      if (mine === latest.current) setError((problem as Error).message);
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);


  const source: Source | null = tab !== "own" ? { sample: tab } : checked && { files: checked };
  const again = (at: string, fixes: Fix[], advise = false) => source && void ask(source, at, fixes, advise);

  const show = (next: Tab) => {
    latest.current++;
    setTab(next);
    setError("");
    setBusy(false);
    setReport(null);
    setWindow(WINDOW);
    if (next !== "own") void ask({ sample: next }, WINDOW, []);
    else if (checked) void ask({ files: checked }, windowFor(checked.runs, WINDOW), []);
  };
  const shown = useRef(show);
  shown.current = show;
  useEffect(() => {
    const follow = () => shown.current(named());
    follow();
    globalThis.addEventListener("hashchange", follow);
    return () => globalThis.removeEventListener("hashchange", follow);
  }, []);
  const open = (next: Tab) => {
    if (named() === next) show(next);
    else location.hash = next;
  };
  const reset = () => {
    setFiles(null);
    setChecked(null);
    open("production");
  };
  const fixes = report?.fixes ?? [];

  const moveWindow = (value: string) => {
    if (!value) return;
    setWindow(`${value}:00Z`);
    again(`${value}:00Z`, fixes);
  };

  return (
    <>
      <header className="bar">
        <strong>Parked run release desk</strong>
        <nav aria-label="Which release to check">
          {([["production", "Production"], ["staging", "Staging"], ["own", "Your own files"]] as const).map(([id, text]) => (
            <button key={id} aria-pressed={tab === id} onClick={() => open(id)}>{text}</button>
          ))}
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        <p className="intro">
          For the person who releases an <strong>AI agent platform on AWS</strong>. It reads the Terraform plan and says
          which open agent runs the release would break. Most of them wait for a person’s approval.{" "}
          <strong>Press a run to see why, then take the advice.</strong>
        </p>
        {tab === "own" && (
          <OwnFiles
            files={files}
            onChange={setFiles}
            onError={setError}
            onCheck={(mine) => {
              setChecked(mine);
              setReport(null);
              void ask({ files: mine }, windowFor(mine.runs, window), []);
            }}
          />
        )}
        {error && (
          <p className="error" role="alert">
            {error} {report && `The answer below is still the one for ${when(report.window)} UTC. `}
            {source && <button onClick={() => last.current()}>Try again</button>}
          </p>
        )}
        {!report && !error && (tab !== "own" || busy) && <p className="loading">Following every open run…</p>}
        {report && (
          <>
            <section className={`verdict ${report.verdict}`} aria-live="polite">
              <div>
                {tab !== "own" && <p className="which">Release 2026.51 to {tab}</p>}
                <h1>{report.headline}</h1>
                <p>{report.because}</p>
                {report.verdict === "hold" && report.findings.some((f) => f.open && f.advice) && (
                  <button className="advice" disabled={busy} onClick={() => again(window, fixes, true)}>
                    {busy ? "Trying each way out…" : "Take the advice for all"}
                  </button>
                )}
              </div>
              <label>
                Release window (UTC)
                <input
                  type="datetime-local"
                  value={window.slice(0, 16)}
                  onChange={(e) => moveWindow(e.target.value)}
                />
                <small>Open runs exported {when(report.exportedAt)}</small>
              </label>
            </section>
            <div className="columns">
              <Runs report={report} />
              <Findings
                report={report}
                busy={busy}
                onPick={(finding, option) => again(window, toggle(fixes, finding, option))}
                onWait={(at) => again(at, fixes)}
                onUndo={() => again(window, [])}
              />
            </div>
            <Plan report={report} />
          </>
        )}
      </main>
      <footer>
        All jobs, workflows and accounts are invented. The two plans are real Terraform output, made against a local AWS emulator.
      </footer>
    </>
  );
}
