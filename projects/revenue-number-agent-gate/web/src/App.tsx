import { useCallback, useEffect, useRef, useState } from "react";
import { Agents } from "./Agents.tsx";
import { decide, getSample, type Order, type Result, type Texts, type Write } from "./api.ts";
import { Bridge } from "./Bridge.tsx";
import { TablesPage } from "./TablesPage.tsx";
import { answer, count, headline, setLoad, usd } from "./words.ts";
import { WriteBack } from "./WriteBack.tsx";

const KEY = "revenue-gate-1";
const saved = (): Order | null => {
  try {
    const o = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Order | null;
    return o && typeof o.crm === "string" && Array.isArray(o.reads) && Array.isArray(o.writes) ? o : null;
  } catch { return null; }
};
type Tab = "gate" | "tables";
const tabOf = (): Tab => (location.hash === "#tables" ? "tables" : "gate");
const setTab = (t: Tab) => { if (tabOf() !== t) location.hash = t === "tables" ? "tables" : ""; };
const start = (t: Texts): Order => ({ ...t, reads: [], writes: [] });

export function App() {
  const [order, setOrder] = useState<Order | null>(saved);
  const [shown, setShown] = useState<{ order: Order; now: Result; before: Result | null } | null>(null);
  const [error, setError] = useState("");
  const [tab, showTab] = useState<Tab>(tabOf);
  const [draft, setDraft] = useState<Texts | null>(null);
  const [round, setRound] = useState(0);
  const latest = useRef<Result | null>(null);

  useEffect(() => {
    const follow = () => showTab(tabOf());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  const reset = useCallback(async () => {
    setError("");
    try { const t = await getSample(); latest.current = null; setShown(null); setDraft(null); setOrder(start(t)); setTab("gate"); setRound((r) => r + 1); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { if (!order) void reset(); }, [order, reset]);

  useEffect(() => {
    if (!order) return;
    try { sessionStorage.setItem(KEY, JSON.stringify(order)); } catch { /* storage full or blocked: the tab still works */ }
    const stop = new AbortController();
    setError("");
    decide(order, stop.signal).then((now) => { setShown({ order, now, before: latest.current }); latest.current = now; })
      .catch((e: Error) => { if (e.name !== "AbortError") setError(e.message); });
    return () => stop.abort();
  }, [order, round]);

  const change = (part: Partial<Order>) => order && setOrder({ ...order, ...part });
  return (
    <>
      <header>
        <p className="brand">Revenue number agent gate</p>
        <nav>
          <button className={tab === "gate" ? "tab on" : "tab"} onClick={() => setTab("gate")}>Today's decision</button>
          <button className={tab === "tables" ? "tab on" : "tab"} onClick={() => setTab("tables")} disabled={!order}>Tables and contracts</button>
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {error && <div className="problem" role="alert"><p><b>{shown ? "This could not be worked out, so the page shows the last result." : "This could not be worked out."}</b> {error}</p>
          <p><button onClick={() => (order ? setRound((r) => r + 1) : void reset())}>Try again</button></p></div>}
        {tab === "tables" && order
          ? <TablesPage key={round} draft={draft ?? order} setDraft={setDraft} check={async (t) => { const next = { ...order, ...t, writes: [] as Write[] }; await decide(next); latest.current = null; setDraft(null); setOrder(next); setTab("gate"); scrollTo(0, 0); }} />
          : shown && order ? <Gate {...shown} round={round} busy={shown.order !== order} change={change} /> : !error && <p className="wait">Comparing the three systems…</p>}
      </main>
    </>
  );
}

const LONG: Record<string, string> = { crm: "CRM", billing: "Billing", ledger: "Ledger" };
const SAY: Record<string, string> = { crm: "what was sold", billing: "what is charged, the record" };

function Gate({ round, order, now, before, busy, change }: { round: number; order: Order; now: Result; before: Result | null; busy: boolean; change: (p: Partial<Order>) => void }) {
  const ours = now.causes.filter((c) => c.who === "ours").length;
  return (
    <div className={busy ? "busy" : undefined} aria-busy={busy}>
      <section className="lead">
        <p className="who">For the person who owns the data that agents and reports read. This page compares three systems firm by firm and says which agents may use the numbers today.</p>
        <h1>{headline(now)}</h1>
        <p className="answer" role="status">{answer(now, before)}</p>
        {ours > 0 && <p className="start"><b>Start here:</b> press "Correct in the data layer" below. {count(ours, "cause is", "causes are")} our own misreading, so no source system has to change for {ours === 1 ? "it" : "them"}.</p>}
        <p className="small">The sample company, its firms and all amounts are invented.</p>
      </section>
      <dl className="three">
        {now.loads.map((l) => {
          const value = now.totals[l.system as keyof Result["totals"]];
          return (
            <div key={l.system} className={l.problem ? "late" : undefined}>
              <dt>{LONG[l.system]} <span>{SAY[l.system] ?? `what was booked for ${now.booked_month}`}</span></dt>
              <dd>{usd(value)}</dd>
              <p>{l.problem ? `Stopped: ${l.problem}.` : `Loaded ${l.loaded_at}. Owner: ${l.owner}.`}</p>
            </div>
          );
        })}
      </dl>
      <div className="split">
        <Bridge now={now} order={order} read={(id, on) => change({ reads: [...order.reads.filter((r) => r !== id), ...(on ? [id] : [])] })} />
        <div>
          <Agents now={now} late={(system, at) => change({ loads: setLoad(order.loads, system, at) })} today={order.now} />
          <WriteBack key={round} order={order} written={now.written} write={(writes) => change({ writes: [...order.writes, ...writes] })} />
        </div>
      </div>
    </div>
  );
}
