import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import Files from "./Files";
import Guides from "./Guides";
import Note from "./Note";
import Shipped from "./Shipped";
import type { Result, Work } from "./types";
import { clock, day, headline } from "./view";

const TABS = ["Guides", "What shipped", "Release note", "Files and settings"] as const;
export type Tab = (typeof TABS)[number];
const STORE = "stale-guide-finder";

export interface Desk {
  work: Work;
  result: Result;
  busy: boolean;
  /** Check a new state. It replaces the old one only when the check succeeds. */
  apply: (next: Work, done?: string) => Promise<Result | null>;
  /** The same, for use inside attempt(). */
  commit: (next: Work) => Promise<Result>;
  say: (message: string, bad?: boolean) => void;
  attempt: (task: () => Promise<void>) => Promise<void>;
}

function saved(): Work | null {
  try {
    return JSON.parse(sessionStorage.getItem(STORE) ?? "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [tab, setTab] = useState<Tab>("Guides");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null);
  const [round, setRound] = useState(0);
  const running = useRef(false);

  const say = useCallback((text: string, bad = false) => setMessage({ text, bad }), []);

  const attempt = useCallback(
    async (task: () => Promise<void>) => {
      if (running.current) return;
      running.current = true;
      setBusy(true);
      setMessage(null);
      try {
        await task();
      } catch (e) {
        say((e as Error).message, true);
      } finally {
        running.current = false;
        setBusy(false);
      }
    },
    [say],
  );

  const commit = useCallback(async (next: Work) => {
    const fresh = await api.check(next);
    setWork(next);
    setResult(fresh);
    try {
      sessionStorage.setItem(STORE, JSON.stringify(next));
    } catch {
      sessionStorage.removeItem(STORE); // too large for the browser: lost on reload, not wrong
    }
    return fresh;
  }, []);

  const apply = useCallback(
    async (next: Work, done?: string) => {
      let fresh: Result | null = null;
      await attempt(async () => {
        fresh = await commit(next);
        if (done) say(done);
      });
      return fresh;
    },
    [attempt, commit, say],
  );

  const reset = useCallback(
    (done?: string) =>
      attempt(async () => {
        await commit(await api.loadSample());
        setRound((n) => n + 1);
        setTab("Guides");
        if (done) say(done);
      }),
    [attempt, commit, say],
  );

  useEffect(() => {
    const kept = saved();
    if (!kept) {
      void reset();
      return;
    }
    void attempt(async () => {
      try {
        await commit(kept);
      } catch {
        await commit(await api.loadSample());
      }
    });
  }, [attempt, commit, reset]);

  const hotfix = () =>
    attempt(async () => {
      if (!work) return;
      const { version, as_of } = await api.loadHotfix();
      const fresh = await commit({ ...work, versions: [...work.versions, version], as_of });
      const again = fresh.documents.filter((d) => d.status === "reopened").length;
      say(
        `Release ${version.label} loaded. ` +
          (again
            ? `${again} approved ${again === 1 ? "guide is" : "guides are"} open again.`
            : "Every sentence was tested again."),
      );
    });

  if (!work || !result) {
    return (
      <main className="loading">
        <p role="status">{message?.text ?? "Reading the solution and the guides…"}</p>
        {message && <button onClick={() => void reset()}>Try again</button>}
      </main>
    );
  }

  const desk: Desk = { work, result, busy, apply, commit, say, attempt };
  const due = result.documents
    .filter((d) => d.due)
    .sort((a, b) => a.due!.localeCompare(b.due!))[0];
  const skips = result.clocks.find((c) => c.due === due?.due)?.skipped ?? [];
  const told = work.versions.some((v) => v.notice.trim());
  const silent = told ? result.changes.filter((c) => !c.announced).length : 0;
  const sample =
    work.versions.map((v) => v.label).join() === "1.7,1.8" &&
    "CanvasApps/purchase_requests/Src/Home.pa.yaml" in work.versions[0].files;
  const settled = result.documents.filter((d) => ["approved", "current"].includes(d.status));

  return (
    <>
      <header className="top">
        <p className="name">Stale Guide Finder</p>
        <nav aria-label="Views">
          {TABS.map((t) => (
            <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </nav>
        <div className="tools">
          {sample && (
            <button className="dark" disabled={busy} onClick={() => void hotfix()}>
              Load hotfix 1.8.1
            </button>
          )}
          <button
            className="dark"
            disabled={busy}
            onClick={() => void reset("Sample data is back to the start.")}
          >
            Reset sample data
          </button>
        </div>
      </header>

      <section className="lead" aria-label="Summary">
        <h1>{headline(result)}</h1>
        <p>
          {due && (
            <>
              <strong className={due.days_left! < 0 ? "late" : ""}>
                First update due {day(due.due!, true)}, {clock(due.days_left)}.
              </strong>{" "}
              Five business days after approval
              {skips.length > 0 && `, not counting ${skips.join(" and ")}`}.{" "}
            </>
          )}
          {silent > 0 && (
            <>
              <button className="link" onClick={() => setTab("What shipped")}>
                {silent} of {result.changes.length} changes were not in the change notice
              </button>
              .{" "}
            </>
          )}
          {settled.length} of {result.documents.length} guides {settled.length === 1 ? "is" : "are"} settled.
        </p>
        {result.notices.map((n) => (
          <p key={n} className="notice">
            {n}
          </p>
        ))}
      </section>

      <p role="status" className={`message ${message ? (message.bad ? "bad" : "good") : ""}`}>
        {message?.text}
      </p>

      <main key={round}>
        {tab === "Guides" && <Guides {...desk} />}
        {tab === "What shipped" && <Shipped {...desk} />}
        {tab === "Release note" && <Note {...desk} />}
        {tab === "Files and settings" && <Files {...desk} toGuides={() => setTab("Guides")} />}
      </main>
    </>
  );
}
