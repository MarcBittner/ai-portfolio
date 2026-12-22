import { useEffect, useState } from "react";
import { call, type Case, type Site } from "./api";
import { CaseView } from "./CaseView";
import { NewSite } from "./NewSite";
import { PlantSummary } from "./PlantSummary";

const TABS = ["Alarms", "Plant summary", "Add a site"] as const;

export function App() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [tab, setTab] = useState<(typeof TABS)[number]>("Alarms");
  const [open, setOpen] = useState<Case | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const site = sites.find((s) => s.id === siteId);

  useEffect(() => {
    call<Site[]>("/api/sites").then((s) => { setSites(s); setSiteId(s[0].id); }).catch((e) => setError(e.message));
  }, []);

  async function diagnose(asset: string) {
    setBusy(asset); setError("");
    try { setOpen(await call<Case>(`/api/sites/${siteId}/investigate/${asset}`, {})); }
    catch (e) { setError((e as Error).message); }
    setBusy("");
  }

  async function reset() {
    await call("/api/reset", {});
    setOpen(null); setTab("Alarms");
  }

  return (
    <>
      <header>
        <div>
          <h1>Pump alarm to work order</h1>
          <p>Agents read the sensor history, the equipment graph and the maintenance records. You approve the job.</p>
        </div>
        <div className="controls">
          <label>Site
            <select value={siteId} onChange={(e) => { setSiteId(e.target.value); setOpen(null); }}>
              {sites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </label>
          <button className="quiet" onClick={reset}>Reset demo</button>
        </div>
      </header>
      <nav>
        {TABS.map((t) => <button key={t} aria-current={t === tab} onClick={() => setTab(t)}>{t}</button>)}
        <span>Invented plant data</span>
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {site && tab === "Alarms" && (
        <main className="split">
          <aside>
            <h2>{site.shift}: {site.alarms.length} pump alarms</h2>
            {site.alarms.map((a) => (
              <div key={a.asset} className={"alarm" + (open?.asset === a.asset ? " on" : "")}>
                <strong>{a.asset}</strong> {a.name}
                <div className="hot">{a.text} ({a.sensor})</div>
                <button disabled={!!busy} onClick={() => diagnose(a.asset)}>
                  {busy === a.asset ? "Agents working…" : `Diagnose ${a.asset}`}
                </button>
              </div>
            ))}
          </aside>
          {open ? (
            <CaseView key={open.asset} data={open} onOrder={(o) => setOpen({ ...open, work_order: o })} />
          ) : (
            <section className="empty">
              <h2>Pick an alarm and press Diagnose</h2>
              <p>You get the likely cause with the readings for and against it, the records it relied on, and a draft work order.</p>
            </section>
          )}
        </main>
      )}
      {site && tab === "Plant summary" && <PlantSummary siteId={site.id} />}
      {site && tab === "Add a site" && <NewSite key={site.id} siteId={site.id} />}
    </>
  );
}
