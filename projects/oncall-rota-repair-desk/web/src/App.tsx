import { useCallback, useEffect, useRef, useState } from "react";
import { ask, Refused } from "./api";
import { ClientScreen } from "./ClientScreen";
import { RotaScreen } from "./RotaScreen";
import { TeamScreen } from "./TeamScreen";
import type { Change, Check, Plan } from "./types";
import { WeakScreen } from "./WeakScreen";

const KEY = "rota-desk-plan-1";
const tabs = ["Rota", "New client", "Weak points", "Team and agreements"] as const;
type Tab = (typeof tabs)[number];

/** What every screen gets: the plan in this browser and the ways to change it. */
export type DeskProps = {
  plan: Plan;
  check: Check;
  use: (plan: Plan, note?: string, changes?: Change[]) => void;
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
  const [tab, setTab] = useState<Tab>("Rota");
  const turn = useRef(0);

  /** Shows a plan only once the server has checked it, so the rota and its verdict always belong together. */
  const load = useCallback(async (next: Plan) => {
    const mine = ++turn.current;
    try {
      const result = await ask<Check>("check", next);
      if (mine !== turn.current) return false;
      setPlan(next); setCheck(result); setErrors([]); save(next);
      return true;
    } catch (e) {
      if (mine === turn.current) setErrors(errorsOf(e));
      return false;
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      if (await load(await ask<Plan>("sample"))) { setPast([]); setNote(null); setTab("Rota"); }
    } catch (e) { setErrors(errorsOf(e)); }
  }, [load]);

  useEffect(() => {
    const old = saved();
    (async () => { if (!old || !(await load(old))) await reset(); })();
  }, [load, reset]);

  const use = useCallback(async (next: Plan, text = "", changes: Change[] = []) => {
    const before = plan;
    if (!(await load(next))) return;
    if (before) setPast((p) => [...p.slice(-19), before]);
    setNote(text ? { text, changes } : null);
  }, [load, plan]);

  const undo = async () => {
    const last = past[past.length - 1];
    if (last && await load(last)) { setPast((p) => p.slice(0, -1)); setNote(null); }
  };

  const props = plan && check ? { plan, check, use, fail: (e: unknown) => setErrors(errorsOf(e)) } : null;
  return (
    <>
      <header>
        <h1>On-call rota repair desk</h1>
        <nav aria-label="Screens">
          {tabs.map((t) => <button key={t} className="tab" aria-current={t === tab ? "page" : undefined} onClick={() => { setTab(t); setErrors([]); setNote(null); }}>{t}</button>)}
        </nav>
        <div className="tools">
          <button className="quiet" disabled={past.length === 0} onClick={undo}>Undo</button>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        {errors.length > 0 && (
          <div className="errors" role="alert">
            <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
            <button className="quiet" onClick={() => setErrors([])}>Dismiss</button>
          </div>
        )}
        {note && <Note {...note} close={() => setNote(null)} />}
        {!props ? <p className="wait">{errors.length ? <button onClick={reset}>Try again</button> : "Checking the rota…"}</p>
          : tab === "Rota" ? <RotaScreen {...props} />
          : tab === "New client" ? <ClientScreen {...props} />
          : tab === "Weak points" ? <WeakScreen {...props} />
          : <TeamScreen {...props} />}
      </main>
      <footer>The team, the clients and all numbers are invented. Your plan stays in this browser; the server works on it and keeps nothing.</footer>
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
