import { useCallback, useEffect, useRef, useState } from "react";
import { ask, planIsUnusable, Refused } from "./api";
import { ClientScreen } from "./ClientScreen";
import { RotaScreen } from "./RotaScreen";
import { TeamScreen } from "./TeamScreen";
import type { Change, Check, Plan } from "./types";
import { WeakScreen } from "./WeakScreen";

const KEY = "rota-desk-plan-1";
const tabs = ["Rota", "New client", "Weak points", "Team and agreements"] as const;
type Tab = (typeof tabs)[number];
const slug = (t: Tab) => t.toLowerCase().replace(/ /g, "-");
const tabHere = (): Tab => tabs.find((t) => slug(t) === window.location.hash.slice(1)) ?? "Rota";

/** What every screen gets: the plan in this browser and the ways to change it. */
export type DeskProps = {
  plan: Plan;
  check: Check;
  /** Answers false when nothing changed, so a field can show the plan's value again. */
  use: (change: Plan | ((p: Plan) => Plan), note?: string, changes?: Change[]) => Promise<boolean>;
  fail: (e: unknown) => void;
};

export const errorsOf = (e: unknown) => e instanceof Refused ? e.errors : ["Something went wrong on this page. Reload it and try again."];

function saved(): Plan | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
}
function save(plan: Plan) {
  try { localStorage.setItem(KEY, JSON.stringify(plan)); } catch { /* private windows may refuse storage; the page still works */ }
}

export function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [check, setCheck] = useState<Check | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [note, setNote] = useState<{ text: string; changes: Change[] } | null>(null);
  const [past, setPast] = useState<Plan[]>([]);
  const [tab, setTab] = useState<Tab>(tabHere);
  const live = useRef<Plan | null>(null);
  const line = useRef<Promise<unknown>>(Promise.resolve());

  /** Changes run one after another, each on the result of the one before, so two quick presses both count. */
  const queue = useCallback(<T,>(job: () => Promise<T>): Promise<T> => {
    const mine = line.current.then(job);
    line.current = mine.catch(() => undefined);
    return mine;
  }, []);

  /** Shows a plan only once the server has checked it, so the rota and its verdict always belong together. */
  const show = useCallback(async (next: Plan) => {
    const result = await ask<Check>("check", next);
    live.current = next;
    setPlan(next); setCheck(result); setErrors([]); save(next);
  }, []);

  const go = useCallback((t: Tab) => {
    if (t !== tabHere()) window.history.pushState(null, "", t === "Rota" ? window.location.pathname : `#${slug(t)}`);
    setTab(t); setErrors([]); setNote(null);
  }, []);
  useEffect(() => {
    const back = () => { setTab(tabHere()); setErrors([]); setNote(null); };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const reset = useCallback(() => queue(async () => {
    try { await show(await ask<Plan>("sample")); setPast([]); go("Rota"); } catch (e) { setErrors(errorsOf(e)); }
  }), [go, queue, show]);

  const open = useCallback(() => queue(async () => {
    if (live.current) return;
    setErrors([]);
    try {
      const old = saved();
      if (old) {
        try { return await show(old); } catch (e) { if (!planIsUnusable(e)) throw e; }
      }
      await show(await ask<Plan>("sample"));
    } catch (e) { setErrors(errorsOf(e)); }
  }), [queue, show]);
  useEffect(() => { void open(); }, [open]);

  const use = useCallback((change: Plan | ((p: Plan) => Plan), text = "", changes: Change[] = []) => queue(async () => {
    const before = live.current;
    if (!before) return false;
    const next = typeof change === "function" ? change(before) : change;
    const same = JSON.stringify(next) === JSON.stringify(before);
    if (!same) {
      try { await show(next); } catch (e) { setErrors(errorsOf(e)); return false; }
      setPast((p) => [...p.slice(-19), before]);
    }
    setNote(text ? { text, changes } : null);
    if (text) window.scrollTo({ top: 0, behavior: "smooth" });
    return !same;
  }), [queue, show]);

  const undo = () => queue(async () => {
    const last = past[past.length - 1];
    if (!last || last === live.current) return;
    try { await show(last); setPast((p) => p.slice(0, -1)); setNote(null); } catch (e) { setErrors(errorsOf(e)); }
  });

  const props = plan && check ? { plan, check, use, fail: (e: unknown) => setErrors(errorsOf(e)) } : null;
  return (
    <>
      <header>
        <h1>On-call rota repair desk</h1>
        <nav aria-label="Screens">
          {tabs.map((t) => <button key={t} className="tab" aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>{t}</button>)}
        </nav>
        <div className="tools">
          <button className="quiet" disabled={past.length === 0} onClick={undo}>Undo</button>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        {tab === "Rota" && <p className="intro">For the manager of an application support team. Checks an on-call rota against skills, contracts, time zones and the response times promised to clients, then finds one that holds. The sample team is invented. <button className="link" onClick={() => go("Team and agreements")}>Load your own</button></p>}
        {errors.length > 0 && (
          <div className="errors" role="alert">
            <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
            <button className="quiet" onClick={() => setErrors([])}>Dismiss</button>
          </div>
        )}
        {note && <Note {...note} close={() => setNote(null)} />}
        {!props ? <p className="wait">{errors.length ? <button onClick={() => void open()}>Try again</button> : "Checking the rota…"}</p>
          : tab === "Rota" ? <RotaScreen {...props} />
          : tab === "New client" ? <ClientScreen {...props} />
          : tab === "Weak points" ? <WeakScreen {...props} />
          : <TeamScreen {...props} />}
      </main>
      <footer>The sample team, its clients and their numbers are invented. Your plan stays in this browser; the server works on it and keeps nothing.</footer>
    </>
  );
}

function Note({ text, changes, close }: { text: string; changes: Change[]; close: () => void }) {
  const [copied, setCopied] = useState("");
  const lines = changes.map((c) => `${c.name} ${c.text}`);
  const copy = async () => {
    try { await navigator.clipboard.writeText(lines.join("\n")); setCopied("Copied"); } catch { setCopied("Select the text and copy it"); }
  };
  return (
    <section className="note" role="status">
      <div className="row spread"><strong>{text}</strong><button className="quiet" onClick={close}>Close</button></div>
      {lines.length > 0 && <>
        <h3>Who to tell</h3>
        <ul>{lines.map((l) => <li key={l}>{l}</li>)}</ul>
        <button className="quiet" onClick={copy}>{copied || "Copy for the team"}</button>
      </>}
    </section>
  );
}
