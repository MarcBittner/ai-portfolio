import { useCallback, useEffect, useRef, useState } from "react";
import Agreements from "./Agreements";
import { Refused, call } from "./api";
import PlanView from "./PlanView";
import Tables from "./Tables";
import type { Plan, Use, Workbook } from "./types";
import { changes } from "./view";

const KEY = "groundwork-desk";
type Tab = "plan" | "agreements" | "tables" | "note";

function remembered(): Workbook | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
}
function remember(wb: Workbook | null): void {
  try { if (wb) localStorage.setItem(KEY, JSON.stringify(wb)); else localStorage.removeItem(KEY); } catch { /* private window */ }
}

export default function App() {
  const [wb, setWb] = useState<Workbook | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [uses, setUses] = useState<Record<Use, string> | null>(null);
  const [tab, setTab] = useState<Tab>("plan");
  const [deal, setDeal] = useState("");
  const [moved, setMoved] = useState<{ list: string[]; back: Workbook } | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  /** Plans a changed workbook. The old one stays on screen until the server accepts the new one. */
  const apply = useCallback(async (next: Workbook, compare: { wb: Workbook; plan: Plan } | null): Promise<boolean> => {
    const mine = ++latest.current;
    setBusy(true);
    try {
      const p = await call<Plan>("/api/plan", next);
      if (mine !== latest.current) return false;
      setWb(next); setPlan(p); setErrors([]); setCopied(""); remember(next);
      setMoved(compare ? { list: changes(next, compare.plan, p), back: compare.wb } : null);
      return true;
    } catch (e) {
      if (mine === latest.current) setErrors(e instanceof Refused ? e.errors : [String(e)]);
      return false;
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);

  const change = (next: Workbook) => apply(next, wb && plan ? { wb, plan } : null);

  const start = useCallback(async (fresh: boolean) => {
    try {
      const s = await call<{ workbook: Workbook; uses: Record<Use, string> }>("/api/sample");
      setUses(s.uses);
      const old = fresh ? null : remembered();
      if (old && await apply(old, null)) return;
      remember(null);
      await apply(s.workbook, null);
      setRound((n) => n + 1);
    } catch (e) {
      setErrors(e instanceof Refused ? e.errors : [String(e)]);
    }
  }, [apply]);
  useEffect(() => { void start(false); }, [start]);

  const open = (id: string) => { setDeal(id); setTab("agreements"); };
  const copy = async () => {
    try { await navigator.clipboard.writeText(plan!.note); setCopied("Copied."); }
    catch { document.querySelector<HTMLTextAreaElement>("#note")?.select(); setCopied("Press Ctrl+C or Cmd+C to copy the selected text."); }
  };

  const unread = wb?.agreements.filter((a) => a.unread).length ?? 0;
  const tabs: [Tab, string][] = [["plan", "Plan"], ["agreements", unread ? `Agreements (${unread} unread)` : "Agreements"],
    ["tables", "Your data"], ["note", "Note to leadership"]];

  return (
    <main>
      <header>
        <div>
          <h1>AI use case groundwork desk</h1>
          <p>Which AI requests can the data team promise, once the data, the agreements and the people are counted?</p>
        </div>
        <button className="quiet" onClick={() => { setTab("plan"); void start(true); }}>Reset sample data</button>
      </header>
      <nav aria-label="Sections">
        {tabs.map(([k, label]) => (
          <button key={k} className={tab === k ? "tab on" : "tab"} aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{label}</button>
        ))}
        <span className="busy" role="status">{busy ? "Working out the plan..." : ""}</span>
      </nav>
      {errors.length > 0 && <div role="alert"><strong>The plan did not change.</strong><ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
      {!wb && errors.length > 0 && <button onClick={() => void start(false)}>Try again</button>}
      {moved && tab === "plan" && (
        <section className="moved" aria-live="polite">
          <h2>What that changed</h2>
          {moved.list.length ? <ul>{moved.list.map((m) => <li key={m}>{m}</li>)}</ul> : <p>Nothing. The advice is the same.</p>}
          <button className="quiet" onClick={() => void apply(moved.back, null)}>Undo</button>
        </section>
      )}
      {wb && plan && uses && (
        <>
          {tab === "plan" && <PlanView wb={wb} plan={plan} uses={uses} change={change} open={open} />}
          {tab === "agreements" && <Agreements key={`${round}:${deal}`} wb={wb} uses={uses} start={deal}
            use={async (next) => { if (await change(next)) { setTab("plan"); window.scrollTo(0, 0); } }}
            add={(next) => change(next)} />}
          {tab === "tables" && <Tables wb={wb} use={async (next) => {
            if (await apply(next, null)) { setTab("plan"); window.scrollTo(0, 0); }
          }} />}
          {tab === "note" && (
            <section className="panel">
              <h2>Note to leadership</h2>
              <p className="soft">Written by code from the plan. Change the plan and the note changes.</p>
              <textarea id="note" readOnly rows={Math.min(34, plan.note.split("\n").length + 4)} value={plan.note} aria-label="Note to leadership" />
              <button onClick={() => void copy()}>Copy note</button> <span role="status">{copied}</span>
            </section>
          )}
        </>
      )}
      <footer>All people, programs, agreements and amounts are invented. Your changes stay in this browser.</footer>
    </main>
  );
}
