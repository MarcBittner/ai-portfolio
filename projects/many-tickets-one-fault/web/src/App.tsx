import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { FaultView } from "./FaultView";
import { FilesView } from "./FilesView";
import { Morning } from "./Morning";
import type { Change, Files, Report } from "./types";
import { decoded } from "./view";

const KEEP = "case";
type Case = { files: Files; changes: Change[] };

function kept(): Case | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
  } catch {
    return null;
  }
}

function keep(c: Case) {
  try {
    sessionStorage.setItem(KEEP, JSON.stringify(c));
  } catch {
    // Without storage the case lives until the page is reloaded.
  }
}

const go = (to: string) => {
  location.hash = to;
};

export function App() {
  const [now, setNow] = useState<Case | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [route, setRoute] = useState(location.hash.slice(1) || "/");
  const [draft, setDraft] = useState<Files | null>(null);
  const [resets, setResets] = useState(0);
  const latest = useRef(0);

  useEffect(() => {
    const onHash = () => {
      const to = location.hash.slice(1) || "/";
      setRoute(to);
      if (to !== "/") setNotice("");
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  const show = useCallback((c: Case, r: Report) => {
    latest.current++;
    setNow(c);
    setReport(r);
    keep(c);
    setError("");
  }, []);

  const open = useCallback(async (c: Case) => {
    const turn = ++latest.current;
    const r = await api.triage(c.files, c.changes);
    if (turn === latest.current) show(c, r);
  }, [show]);

  const reset = useCallback(async () => {
    try {
      await open({ files: await api.sample(), changes: [] });
      setNotice("");
      setDraft(null);
      setResets((n) => n + 1);
      go("/");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [open]);

  const start = useCallback(async () => {
    const old = kept();
    if (!old) return reset();
    try {
      await open(old);
    } catch (e) {
      // Only files that the server read and refused are given up. A server that is waking up is no reason to lose them.
      if (e instanceof api.ApiError && e.refused) await reset();
      else setError((e as Error).message);
    }
  }, [open, reset]);

  useEffect(() => {
    start();
  }, [start]);

  const undo = async () => {
    if (!now) return;
    try {
      await open({ ...now, changes: now.changes.slice(0, -1) });
      setNotice("The last change is taken back.");
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const letter = route.match(/^\/fault\/(\w+)/)?.[1];
  const ticket = decoded(route.match(/^\/fault\/\w+\/(.+)$/)?.[1]);
  const fault = report?.faults.find((f) => f.letter === letter);

  return (
    <>
      <header className="bar">
        <a href="#/" className="brand">Many tickets, one fault</a>
        <nav>
          <a href="#/" aria-current={!route.startsWith("/files") || undefined}>This morning</a>
          <a href="#/files" aria-current={route.startsWith("/files") || undefined}>Files</a>
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {error && <p className="alert" role="alert">{error} <button onClick={() => {
          setError("");
          if (!now) start();
        }}>
          {now ? "Close" : "Try again"}</button></p>}
        {!report && !error && <p className="wait">Reading the switch logs…</p>}
        {report && now && (route.startsWith("/files")
          ? <FilesView key={`${route} ${resets}`} files={now.files} at={decoded(route.slice(7))} draft={draft} onDraft={setDraft}
              onUse={async (files) => {
                await open({ files, changes: [] });
                setDraft(null);
                setNotice(now.changes.length ? "Your files are in use. The applied changes were cleared." : "Your files are in use.");
                go("/");
              }} />
          : fault
            ? <FaultView key={fault.letter + now.changes.length} fault={fault} ticket={ticket} report={report} files={now.files}
                changes={now.changes} onApplied={(change, r) => {
                  const before = report.tickets.filter((t) => t.state === "fixed").length;
                  const closed = r.tickets.filter((t) => t.state === "fixed").length - before;
                  show({ ...now, changes: [...now.changes, change] }, r);
                  setNotice(`Applied to this copy. ${closed} ${closed === 1 ? "ticket is" : "tickets are"} ready to answer.`);
                  go("/");
                }} />
            : <Morning report={report} changes={now.changes} notice={notice} onUndo={undo} />)}
      </main>
      <footer>The switches, people and tickets of the sample are invented. The app never connects to a device. Your files stay
        in this browser tab and are sent only to work out the answer.</footer>
    </>
  );
}
