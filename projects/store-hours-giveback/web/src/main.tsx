import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { storeBrief } from "./engine/brief";
import type { StorePlan } from "./engine/plan";
import { paidHours } from "./engine/week";
import type { Store } from "./engine/types";
import { Decision } from "./Decision";
import { DataPage, StandardsPage } from "./Sheets";
import { extras, fingerprint, load, sampleState, save, type AppState } from "./state";
import { StoreDay } from "./StoreDay";
import { usePlan } from "./useWorker";
import "./style.css";

const PAGES = { decision: "Decision", store: "Store day", standards: "Routine standards", data: "Your data" } as const;
type Page = keyof typeof PAGES;
const pageNow = (): Page => { const p = location.hash.slice(1); return p in PAGES ? (p as Page) : "decision"; };

function App() {
  const [s, set] = useState<AppState>(load);
  const [page, setPage] = useState<Page>(pageNow);
  const [at, setAt] = useState({ store: "Harbor Street", day: 0 });
  const [said, setSaid] = useState("");
  useEffect(() => save(s), [s]);
  useEffect(() => {
    const go = () => { setPage(pageNow()); scrollTo(0, 0); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);

  const stores = s.stores[s.week];
  const job = useMemo(() => ({ kind: "plan" as const, stores, std: s.std, ask: s.ask, extras: extras(stores, s.start[s.week], s.std) }), [stores, s.std, s.ask, s.start, s.week]);
  const { plan, job: planned, repairs, busy, failed } = usePlan(job);
  const store = stores.find((x) => x.name === at.store) ?? stores[0];
  const current = planned === job ? plan : null;

  const open = (name: string, day = 0) => { setAt({ store: name, day }); location.hash = "store"; };
  const setStores = (next: Store[]) => set((p) => ({ ...p, stores: { ...p.stores, [p.week]: next }, log: { ...p.log, [p.week]: {} }, start: { ...p.start, [p.week]: {} } }));
  const change = (next: Store, note: string[] = [], pay = 0) => set((p) => {
    const old = p.stores[p.week].find((x) => x.name === next.name)!;
    const was = p.start[p.week][next.name] ?? { hours: paidHours(old.shifts), readers: old.readers, pay: 0 };
    return {
    ...p,
    start: { ...p.start, [p.week]: { ...p.start[p.week], [next.name]: { ...was, pay: was.pay + pay } } },
    stores: { ...p.stores, [p.week]: p.stores[p.week].map((x) => (x.name === next.name ? next : x)) },
    log: note.length ? { ...p.log, [p.week]: { ...p.log[p.week], [next.name]: [...(p.log[p.week][next.name] ?? []), ...note] } } : p.log,
    };
  });
  const release = (rows: StorePlan[]) => set((p) => ({
    ...p,
    released: { ...p.released, [p.week]: { ...p.released[p.week], ...Object.fromEntries(rows.map((r) => [r.store.name, { print: fingerprint(r, p.std), brief: storeBrief(r, p.log[p.week][r.store.name]), shifts: r.plan.shifts }])) } },
  }));

  return (
    <>
      <header>
        <a className="brand" href="#decision">Store hours give-back</a>
        <nav>{(Object.keys(PAGES) as Page[]).map((p) => <a key={p} href={`#${p}`} aria-current={p === page ? "page" : undefined}>{PAGES[p]}</a>)}</nav>
        <button className="second" onClick={() => { set(sampleState()); setAt({ store: "Harbor Street", day: 0 }); setSaid("Sample data is back."); setTimeout(() => setSaid(""), 4000); }}>Reset sample data</button>
        <span role="status">{said}</span>
      </header>
      <main>
        {failed && <p className="break" role="alert">The calculation stopped. Reload the page, or press Reset sample data.</p>}
        {page === "decision" && (plan
          ? <Decision {...{ plan, std: s.std, repairs, busy: !current, open, release }} ask={planned?.kind === "plan" ? planned.ask : s.ask} week={s.week} released={s.released[s.week]}
              setAsk={(a) => set((p) => ({ ...p, ask: { ...p.ask, ...a } }))} setWeek={(week) => set((p) => ({ ...p, week }))} />
          : !failed && <p className="wait">Running every store's week...</p>)}
        {page === "store" && store && <StoreDay {...{ stores, store, std: s.std }} row={current?.stores.find((r) => r.store.name === store.name)} daysAhead={s.ask.daysAhead} day={at.day} log={s.log[s.week][store.name] ?? []}
          repair={current ? repairs.find((r) => r.store === store.name) : undefined}
          pick={(name) => setAt({ ...at, store: name })} setDay={(day) => setAt({ store: store.name, day })} change={change} back={() => { location.hash = "decision"; }} />}
        {page === "standards" && <StandardsPage std={s.std} set={(std) => set((p) => ({ ...p, std }))} />}
        {page === "data" && <DataPage stores={stores} use={setStores} />}
      </main>
      <footer>Stores, rosters and figures are invented. Your changes stay in this browser.</footer>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
